#!/usr/bin/env python3
"""Project blocker-layer routing fields onto the canonical census status.

Inputs are the existing census status, the measured blocker evidence artifact
and (optionally) the WAF browser-session evidence. This script only adds
diagnostic fields and blocker queues. It never changes statuses, proof lanes,
authority, repair eligibility, manifests or provider bytes.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from provider_blocker_taxonomy import BLOCKER_ROW_FIELDS, apply_to_row, blocker_counts, blocker_queues, classify_provider


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected JSON object")
    return value


def apply(state: dict[str, Any], blocker_evidence: dict[str, Any], waf_evidence: dict[str, Any]) -> dict[str, Any]:
    providers = [row for row in state.get("providers") or [] if isinstance(row, dict)]
    for row in providers:
        fields = classify_provider(
            row.get("provider"),
            row,
            waf_evidence=waf_evidence,
            blocker_evidence=blocker_evidence,
        )
        if fields.get("blockerClass") == "none":
            for field in BLOCKER_ROW_FIELDS:
                row.pop(field, None)
            continue
        apply_to_row(row, waf_evidence=waf_evidence, blocker_evidence=blocker_evidence)
    state["blockerCounts"] = blocker_counts(providers)
    state["blockerQueues"] = blocker_queues(providers)
    return state


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", type=Path, default=Path("automation/provider-census-status.json"))
    ap.add_argument("--evidence", type=Path, default=Path("automation/provider-blocker-evidence.json"))
    ap.add_argument("--waf", type=Path, default=Path("automation/provider-waf-browser-session-latest.json"))
    ap.add_argument("--output", type=Path, default=None)
    args = ap.parse_args()
    state = load(args.status)
    evidence = load(args.evidence) if args.evidence.is_file() else {}
    waf = load(args.waf) if args.waf.is_file() else {}
    apply(state, evidence, waf)
    output = args.output or args.status
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        "FIELD_PROVIDER_BLOCKER_TAXONOMY "
        f"counts={json.dumps(state['blockerCounts'], sort_keys=True)} "
        f"queues={json.dumps(state['blockerQueues'], sort_keys=True)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
