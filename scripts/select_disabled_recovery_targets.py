#!/usr/bin/env python3
"""Select the next non-publishing disabled recovery target for the Brain lab.

The recovery queue is debt evidence only. Selection never grants proof,
execution, reactivation or publication authority.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from provider_hub_gate import provider_hub_status

QUEUE = ROOT / "automation" / "provider-disabled-recovery-queue.json"
HUBS = ROOT / "provider-hubs.json"
ARTIFACT_RE = re.compile(r"^brain-disabled-recovery-(.+)-[0-9]+$")


def load(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def norm(value: Any) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def completed_providers(paths: list[Path]) -> set[str]:
    completed: set[str] = set()
    for path in paths:
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            value = line.strip()
            if not value:
                continue
            match = ARTIFACT_RE.match(value)
            if match:
                completed.add(norm(match.group(1)))
            elif value.startswith("brain-disabled-recovery-"):
                continue
            else:
                completed.add(norm(value))
    return completed


def build(
    queue_path: Path,
    *,
    completed_paths: list[Path] | None = None,
    exclude: set[str] | None = None,
    limit: int = 1,
    hubs_path: Path = HUBS,
) -> dict[str, Any]:
    queue = load(queue_path, {})
    if not isinstance(queue, dict):
        raise SystemExit("disabled recovery queue is not an object")
    for key in ("proofAuthority", "executionAuthority", "publicationAuthority"):
        if queue.get(key) is not False:
            raise SystemExit(f"disabled recovery queue must keep {key}=false")
    rows = [row for row in queue.get("providers") or [] if isinstance(row, dict)]
    eligible = []
    for row in rows:
        provider = norm(row.get("provider"))
        if not provider:
            continue
        if (
            row.get("brainLabEligible") is not True
            or row.get("productionExecutionAllowed") is not False
            or row.get("publicationAllowed") is not False
        ):
            raise SystemExit(f"{provider}: recovery queue authority flags are unsafe")
        eligible.append(row)
    hubs_doc = load(hubs_path, {})
    hub_map = hubs_doc.get("providers") if isinstance(hubs_doc, dict) and isinstance(hubs_doc.get("providers"), dict) else {}
    completed = completed_providers(completed_paths or [])
    blocked = {norm(value) for value in (exclude or set()) if norm(value)}
    remaining = [
        row for row in eligible
        if norm(row.get("provider")) not in completed
        and norm(row.get("provider")) not in blocked
    ]
    hub_by_provider = {
        norm(row.get("provider")): provider_hub_status(hub_map, norm(row.get("provider")))
        for row in remaining
    }
    remaining.sort(key=lambda row: (
        not hub_by_provider[norm(row.get("provider"))]["hasHub"],
        str(row.get("family") or ""),
        norm(row.get("provider")),
    ))
    selected = remaining[:max(0, limit)]
    return {
        "schemaVersion": 1,
        "authority": "brain-disabled-recovery-queue-dispatch-v1",
        "proofAuthority": False,
        "executionAuthority": False,
        "publicationAuthority": False,
        "queueEligibleCount": len(eligible),
        "completedCount": len(completed & {norm(row.get("provider")) for row in eligible}),
        "remainingCount": len(remaining),
        "remainingWithHubCount": sum(1 for row in remaining if hub_by_provider[norm(row.get("provider"))]["hasHub"]),
        "selected": [
            {
                "provider": norm(row.get("provider")),
                "family": str(row.get("family") or ""),
                "scopes": sorted(str(scope) for scope in row.get("scopes") or []),
                "hasHub": hub_by_provider[norm(row.get("provider"))]["hasHub"],
                "hubUrl": hub_by_provider[norm(row.get("provider"))]["hubUrl"],
                "reactivationAllowed": hub_by_provider[norm(row.get("provider"))]["hasHub"],
            }
            for row in selected
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--queue", type=Path, default=QUEUE)
    parser.add_argument("--completed-file", type=Path, action="append", default=[])
    parser.add_argument("--exclude", default="", help="Comma-separated provider ids to skip")
    parser.add_argument("--hubs", type=Path, default=HUBS)
    parser.add_argument("--limit", type=int, default=1)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    exclude = {norm(value) for value in args.exclude.split(",") if norm(value)}
    report = build(
        args.queue,
        completed_paths=args.completed_file,
        exclude=exclude,
        limit=args.limit,
        hubs_path=args.hubs,
    )
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    selected = ",".join(row["provider"] for row in report["selected"]) or "none"
    print(
        "FIELD_DISABLED_RECOVERY_QUEUE_SELECT "
        f"eligible={report['queueEligibleCount']} completed={report['completedCount']} "
        f"remaining={report['remainingCount']} selected={selected} "
        "proof=false execution=false publication=false"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
