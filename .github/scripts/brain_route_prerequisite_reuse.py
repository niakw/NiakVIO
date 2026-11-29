#!/usr/bin/env python3
"""Reuse only exact-byte, executed provider route proof in FORCE preflight.

This filters unnecessary route discovery; it NEVER grants media/playback proof.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any


def canonical(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def current_route_evidence(row: dict[str, Any], root: Path) -> bool:
    if str(row.get("status") or "").strip().casefold() != "proven":
        return False
    source = row.get("source")
    if not isinstance(source, dict) or source.get("kind") != "niakvio-native-current":
        return False
    name = source.get("path")
    digest = str(source.get("sha256") or "").strip().casefold()
    if not isinstance(name, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        return False
    root = root.resolve()
    path = (root / name).resolve()
    try:
        path.relative_to(root / "providers")
    except ValueError:
        return False
    if not path.is_file():
        return False
    try:
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            return False
    except OSError:
        return False
    try:
        if int(row.get("executionRouteCount") or 0) < 1:
            return False
        routes = row.get("routeData")
        tasks = row.get("tasks")
        if not isinstance(routes, list) or not isinstance(tasks, list):
            return False
        executed_route = any(
            isinstance(route, dict)
            and 200 <= int(route.get("status") or 0) < 300
            and isinstance(route.get("source"), dict)
            and str(route["source"].get("sha256") or "").strip().casefold() == digest
            for route in routes
        )
        executed_task = any(
            isinstance(task, dict)
            and task.get("serverSuccess") is True
            and task.get("workerStatus") == "ok"
            and int(task.get("providerRequestCount") or 0) > 0
            for task in tasks
        )
        return executed_route and executed_task
    except (ValueError, TypeError, OverflowError):
        return False


def pending_route_refresh(providers: list[str], report: object, root: Path) -> tuple[list[str], list[str]]:
    candidates: list[str] = []
    for provider in providers:
        value = canonical(provider)
        if value and value not in candidates:
            candidates.append(value)
    rows = report.get("providers") if isinstance(report, dict) else None
    if not isinstance(rows, list):
        return candidates, []
    matched = {
        canonical(row.get("providerId")): row
        for row in rows if isinstance(row, dict) and canonical(row.get("providerId"))
    }
    reusable = [
        provider for provider in candidates
        if provider in matched and current_route_evidence(matched[provider], root)
    ]
    pending = [provider for provider in candidates if provider not in set(reusable)]
    return pending, reusable


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("providers", nargs="+")
    args = parser.parse_args()
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        report = {}
    pending, reused = pending_route_refresh(args.providers, report, args.root)
    for provider in reused:
        print(
            f"FIELD_FORCE_ROUTE_PREREQUISITE_REUSE provider={provider} "
            "kind=route-only exact_bytes=true playable_authority=false",
            file=sys.stderr,
        )
    for provider in pending:
        print(provider)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
