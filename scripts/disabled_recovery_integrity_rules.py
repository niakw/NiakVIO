#!/usr/bin/env python3
"""Shared integrity rules for disabled-provider recovery evidence.

One source of truth for canonical provider/status normalization,
transport-inconclusive detection, per-lane identity proof and duplicate
cross-fixture payload duration rejection. These helpers are evidence-only and
grant no mutation or publication authority.
"""
from __future__ import annotations

from typing import Any

TRANSPORT_INCONCLUSIVE_STATUSES = {"blocked", "unavailable", "provider-unreachable"}
TRANSPORT_INCONCLUSIVE_FAILURES = {
    "provider-http-blocked",
    "provider-http-unavailable",
    "no-provider-request-observed",
}


def canon(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def transport_inconclusive(rows: list[dict[str, Any]]) -> bool:
    for row in rows:
        if not isinstance(row, dict):
            continue
        if canon(row.get("observed_status") or row.get("status")) in TRANSPORT_INCONCLUSIVE_STATUSES:
            return True
        evidence = row.get("evidence") if isinstance(row.get("evidence"), dict) else {}
        failures = (
            evidence.get("failure_classes")
            if isinstance(evidence.get("failure_classes"), list)
            else []
        )
        if any(canon(value) in TRANSPORT_INCONCLUSIVE_FAILURES for value in failures):
            return True
    return False


def matching_health_rows(health: dict[str, Any], provider: str) -> list[dict[str, Any]]:
    rows = health.get("providers") or health.get("results") or []
    return [
        row
        for row in rows
        if isinstance(row, dict)
        and canon(
            row.get("provider")
            or row.get("canonical_id")
            or row.get("upstream_id")
            or row.get("id")
        )
        == provider
    ]


def declared_lanes(rows: list[dict[str, Any]]) -> set[str]:
    lanes: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        profile = (
            row.get("candidate_profile")
            if isinstance(row.get("candidate_profile"), dict)
            else {}
        )
        raw = profile.get("required_fixture_categories") or []
        for value in raw:
            lane = canon(value)
            if lane:
                lanes.add(lane)
    return lanes


def cross_fixture_duplicate_duration(rows: list[dict[str, Any]]) -> bool:
    durations: dict[int, set[str]] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        for test in row.get("tests") or []:
            if not isinstance(test, dict):
                continue
            fixture = test.get("fixture") if isinstance(test.get("fixture"), dict) else {}
            identity = canon(
                fixture.get("tmdbId")
                or fixture.get("id")
                or fixture.get("label")
                or fixture.get("title")
            )
            lane = canon(fixture.get("category") or fixture.get("mediaType"))
            fixture_key = f"{lane}:{identity}" if identity else lane
            if not fixture_key:
                continue
            for host in test.get("host_results") or []:
                if not isinstance(host, dict):
                    continue
                if not (
                    host.get("playback_verified") is True
                    and host.get("payload_verified") is True
                ):
                    continue
                if (
                    host.get("duration_identity_mismatch") is True
                    or host.get("short_vod_preview") is True
                ):
                    continue
                duration = host.get("media_duration_seconds")
                if not isinstance(duration, (int, float)) or isinstance(duration, bool):
                    continue
                seconds = int(round(float(duration)))
                if seconds <= 0:
                    continue
                durations.setdefault(seconds, set()).add(fixture_key)
    return any(len(fixtures) >= 2 for fixtures in durations.values())


def identity_verified_lane_evidence(
    rows: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    proven: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        for test in row.get("tests") or []:
            if not isinstance(test, dict):
                continue
            fixture = test.get("fixture") if isinstance(test.get("fixture"), dict) else {}
            lane = canon(fixture.get("category") or fixture.get("mediaType"))
            if not lane:
                continue
            hosts = []
            for host in test.get("host_results") or []:
                if not isinstance(host, dict):
                    continue
                if (
                    host.get("playback_verified") is True
                    and host.get("payload_verified") is True
                    and str(host.get("content_identity_status") or "") == "match"
                    and host.get("duration_identity_mismatch") is not True
                ):
                    hosts.append({
                        "host": host.get("host"),
                        "kind": host.get("kind"),
                        "reason": host.get("content_identity_reason"),
                    })
            if hosts:
                proven.setdefault(lane, []).append({
                    "fixture": fixture.get("label") or fixture.get("title") or fixture.get("tmdbId"),
                    "tmdbId": str(fixture.get("tmdbId") or ""),
                    "hosts": hosts,
                })
    return proven


def identity_verified_lanes(rows: list[dict[str, Any]]) -> set[str]:
    lanes: set[str] = set()
    for row in rows:
        lanes.update(identity_verified_lane_evidence([row]))
    return lanes
