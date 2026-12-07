#!/usr/bin/env python3
"""Public, exact and privacy-safe media fixture coordinates for Brain replay."""
from __future__ import annotations
from typing import Any


def _bounded_uint(value: Any, maximum: int) -> int | None:
    if type(value) is int:
        number = value
    elif isinstance(value, str):
        digits = value.strip()
        if not digits or not digits.isascii() or not digits.isdigit():
            return None
        digits = digits.lstrip("0") or "0"
        if len(digits) > len(str(maximum)):
            return None
        number = int(digits)
    else:
        return None
    return number if 0 <= number <= maximum else None


def fixture_coordinate(value: Any) -> str:
    if not isinstance(value, dict):
        return ""
    kind = str(value.get("mediaType") or "").strip().casefold()
    item = str(value.get("tmdbId") or "").strip()
    if kind not in {"movie", "tv", "anime"} or not item.isascii() or not item.isdigit() or not 1 <= len(item) <= 12 or int(item) == 0:
        return ""
    season_value = value.get("season")
    episode_value = value.get("episode")
    season = _bounded_uint(0 if season_value is None or season_value == "" else season_value, 999)
    episode = _bounded_uint(0 if episode_value is None or episode_value == "" else episode_value, 999)
    if season is None or episode is None:
        return ""
    if (kind == "movie" and (season or episode)) or (kind != "movie" and (not season or not episode)):
        return ""
    return f"{kind}:{int(item)}:{season}:{episode}"


def positive_fixture_coordinates(health_result: Any) -> list[str]:
    if not isinstance(health_result, dict) or not isinstance(health_result.get("tests"), list):
        return []
    found: set[str] = set()
    for row in health_result["tests"][:60]:
        if not isinstance(row, dict):
            continue
        playable = _bounded_uint(row.get("streams_playable"), 2**53 - 1)
        contradictions = _bounded_uint(row.get("identity_contradiction_count"), 2**53 - 1)
        if playable is not None and playable > 0 and contradictions == 0:
            key = fixture_coordinate(row.get("fixture"))
            if key:
                found.add(key)
    return sorted(found)[:20]
