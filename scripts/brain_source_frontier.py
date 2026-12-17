#!/usr/bin/env python3
"""Same-execution, redacted HTTP route frontier for sandbox Brain planning.

Route reachability is only a strategy prior. It never asserts content identity,
player access, playable media or authority to publish. Neither raw addresses
nor cookies, tokens, titles, routes, headers or response bodies are propagated.
"""
from __future__ import annotations

from functools import lru_cache
import json
import os
from pathlib import Path
import re
from typing import Any

SHA = re.compile(r"^[0-9a-f]{40}$")
RUN = re.compile(r"^[0-9]{8,20}$")
IDENT = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
ROLES = {"search", "detail", "episode", "season", "player", "embed", "source", "api"}
CATEGORIES = {"movie", "tv", "anime"}
BAD = ("waf", "captcha", "challenge", "cloudflare", "antibot")


def _safe_id(value: object) -> str:
    name = str(value or "").strip().casefold().replace("_", "-")
    return name if IDENT.fullmatch(name) else ""


@lru_cache(maxsize=3)
def load_frontiers(report_path: str, source_sha: str, run_id: str) -> dict[str, dict[str, Any]]:
    """Fail closed on stale/different-scoped source observations."""
    if not SHA.fullmatch(source_sha) or not RUN.fullmatch(run_id):
        return {}
    path = Path(report_path)
    try:
        if not path.is_file() or path.stat().st_size > 4_000_000:
            return {}
        report = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    if not isinstance(report, dict) or report.get("executionSourceSha") != source_sha \
            or str(report.get("executionRunId") or "") != run_id:
        return {}
    rows = report.get("providers")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 10 \
            or report.get("providerCount") != len(rows):
        return {}
    ids = [_safe_id(row.get("providerId")) if isinstance(row, dict) else "" for row in rows]
    if not all(ids) or len(set(ids)) != len(ids):
        return {}

    frontiers: dict[str, dict[str, Any]] = {}
    for provider_id, row in zip(ids, rows):
        if str(row.get("status") or "").casefold() not in ("proven", "no-proven-route"):
            continue
        tasks = row.get("tasks") or []
        if not isinstance(tasks, list):
            continue
        good = []
        for task in tasks[:24]:
            if not isinstance(task, dict):
                continue
            if task.get("serverSuccess") is not True:
                continue
            if str(task.get("workerStatus") or "").casefold() not in ("ok", "success", "no_streams", "no-streams"):
                continue
            if any(word in str(task.get("error") or "").casefold() for word in BAD):
                continue
            requests = task.get("providerRequestCount")
            if type(requests) is not int or not 1 <= requests <= 10000:
                continue
            good.append(task)
        if not good:
            continue
        roles: dict[str, int] = {}
        role_media_types: dict[str, set[str]] = {}
        source_routes = row.get("routeData") or []
        if not isinstance(source_routes, list):
            continue
        for route in source_routes[:512]:
            if not isinstance(route, dict):
                continue
            role = str(route.get("role") or "").strip().casefold()
            status = route.get("status")
            if role not in ROLES or type(status) is not int or not 200 <= status < 300:
                continue
            # A 2xx route alone is not a match to the requested catalogue item.
            roles[role] = min(512, roles.get(role, 0) + 1)
            media = str(route.get("semanticType") or "").strip().casefold()
            if media in CATEGORIES:
                role_media_types.setdefault(role, set()).add(media)
        positive = sum(
            type(task.get("streamCount")) is int and task["streamCount"] > 0
            for task in good
        )
        frontiers[provider_id] = {
            "sameRun": True,
            "sourceShaBound": True,
            "providerResponseObserved": True,
            "roleCounts": roles,
            "roleMediaTypes": {key: sorted(value) for key, value in sorted(role_media_types.items())},
            "sourcePositiveTasks": positive,
            "providerRequestCountBounded": min(10000, sum(task["providerRequestCount"] for task in good)),
            "observationScope": "same-run-provider-http",
            "identityVerified": False,
            "mediaVerified": False,
            "publicationAuthority": False,
        }
    return frontiers


def frontier_for(provider: object) -> dict[str, Any]:
    path = os.environ.get("NUVIO_BRAIN_SOURCE_PROOF_REPORT") or ""
    if not path:
        return {}
    return load_frontiers(
        path, str(os.environ.get("GITHUB_SHA") or "").strip().casefold(),
        str(os.environ.get("GITHUB_RUN_ID") or "").strip(),
    ).get(_safe_id(provider), {})
