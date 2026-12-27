#!/usr/bin/env python3
"""Report the exact Brain/autopilot owner for every remaining provider.

This is a read-only coverage report. It does not mutate manifests, run
providers, or grant publication authority.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_provider_execution_plan import build as build_execution_plan
from provider_hub_gate import provider_hub_status
GLOBAL = ROOT / "manifest.json"
FRANCE = ROOT / "vf/manifest.json"
STATUS = ROOT / "automation/provider-census-status.json"
BATCH = ROOT / "automation/provider-repair-batch-plan-latest.json"
DISABLED_QUEUE = ROOT / "automation/provider-disabled-recovery-queue.json"
EXECUTION = ROOT / "automation/provider-execution-plan-latest.json"
HUBS = ROOT / "provider-hubs.json"


def load(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def norm(value: Any) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def active_providers() -> dict[str, list[str]]:
    active: dict[str, set[str]] = {}
    for scope, path in (("vo", GLOBAL), ("vf", FRANCE)):
        payload = load(path, {})
        for row in payload.get("scrapers") or []:
            if not isinstance(row, dict):
                continue
            provider = norm(row.get("id"))
            if not provider or row.get("enabled") is False:
                continue
            active.setdefault(provider, set()).add(scope)
    return {provider: sorted(scopes) for provider, scopes in active.items()}


def build() -> dict[str, Any]:
    census = load(STATUS, {})
    batch = load(BATCH, {})
    disabled_queue = load(DISABLED_QUEUE, {})
    hubs = load(HUBS, {})
    hub_map = hubs.get("providers") if isinstance(hubs, dict) and isinstance(hubs.get("providers"), dict) else {}
    execution = load(EXECUTION, {})
    execution_current = (
        isinstance(execution, dict)
        and str(execution.get("sourceCensusRunId") or "") == str(census.get("runId") or "")
        and str(execution.get("sourceCensusSha") or "").strip().casefold()
        == str(census.get("triggerSha") or "").strip().casefold()
    )
    if not execution_current:
        execution = build_execution_plan(batch if isinstance(batch, dict) else {}, census if isinstance(census, dict) else {})
    active = active_providers()
    rows = {
        norm(row.get("provider")): row
        for row in census.get("providers") or []
        if isinstance(row, dict) and norm(row.get("provider"))
    }
    lane_by_provider: dict[str, dict[str, Any]] = {}
    for item in execution.get("executions") or []:
        if not isinstance(item, dict):
            continue
        for provider in item.get("providers") or []:
            lane_by_provider[norm(provider)] = item

    in_progress: list[dict[str, Any]] = []
    for provider in sorted(active):
        row = rows.get(provider) or {}
        status = str(row.get("status") or "NO PROOF").strip().upper()
        if status == "FULL OK":
            continue
        assignment = lane_by_provider.get(provider) or {}
        lane = str(assignment.get("lane") or "")
        in_progress.append({
            "provider": provider,
            "scopes": active[provider],
            "status": status,
            "lane": lane,
            "owner": str(assignment.get("owner") or ""),
            "groupId": str(assignment.get("groupId") or ""),
            "dispatchAllowed": assignment.get("dispatchAllowed") is True,
            "covered": bool(lane),
        })

    disabled_rows = [
        row for row in disabled_queue.get("providers") or []
        if isinstance(row, dict) and norm(row.get("provider"))
    ]
    disabled = []
    for row in disabled_rows:
        provider = norm(row.get("provider"))
        hub = provider_hub_status(hub_map, provider)
        disabled.append({
            "provider": provider,
            "scopes": sorted(str(scope) for scope in row.get("scopes") or []),
            "family": str(row.get("family") or ""),
            "lane": "DISABLED_RECOVERY_LAB",
            "owner": "BRAIN_DISABLED_RECOVERY",
            "workflow": "brain-disabled-recovery-lab.yml",
            "brainLabEligible": row.get("brainLabEligible") is True,
            "hasHub": hub["hasHub"],
            "hubUrl": hub["hubUrl"],
            "hubReason": hub["reason"],
            "reactivationAllowed": hub["hasHub"] is True,
            "covered": row.get("brainLabEligible") is True
            and row.get("productionExecutionAllowed") is False
            and row.get("publicationAllowed") is False,
        })

    active_uncovered = [row["provider"] for row in in_progress if not row["covered"]]
    disabled_uncovered = [row["provider"] for row in disabled if not row["covered"]]
    return {
        "schemaVersion": 1,
        "sourceRunId": str(census.get("runId") or ""),
        "sourceTriggerSha": str(census.get("triggerSha") or ""),
        "publicationAuthority": False,
        "activeInProgress": in_progress,
        "disabledReview": disabled,
        "summary": {
            "activeInProgressCount": len(in_progress),
            "activeCoveredCount": len(in_progress) - len(active_uncovered),
            "disabledReviewCount": len(disabled),
            "disabledCoveredCount": len(disabled) - len(disabled_uncovered),
            "disabledWithHubCount": sum(1 for row in disabled if row["hasHub"]),
            "disabledWithoutHubCount": sum(1 for row in disabled if not row["hasHub"]),
            "disabledWithoutHub": [row["provider"] for row in disabled if not row["hasHub"]],
            "activeUncovered": active_uncovered,
            "disabledUncovered": disabled_uncovered,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--allow-uncovered",
        action="store_true",
        help="Write the snapshot and exit 0 even when some providers are uncovered (census refresh workflows).",
    )
    args = parser.parse_args()
    report = build()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = report["summary"]
    print(
        "FIELD_BRAIN_RECOVERY_COVERAGE "
        f"active={summary['activeCoveredCount']}/{summary['activeInProgressCount']} "
        f"disabled={summary['disabledCoveredCount']}/{summary['disabledReviewCount']} "
        f"uncovered={len(summary['activeUncovered']) + len(summary['disabledUncovered'])} "
        "publication=false"
    )
    covered = not summary["activeUncovered"] and not summary["disabledUncovered"]
    if not covered:
        print("FIELD_BRAIN_RECOVERY_COVERAGE_UNCOVERED action=report-written")
    return 0 if covered or args.allow_uncovered else 1


if __name__ == "__main__":
    raise SystemExit(main())
