#!/usr/bin/env python3
"""Fail-closed, non-expanding choice normalization for stale Fast dispatch."""
from __future__ import annotations

import re
import sys
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/provider-fast-repair.yml"


def workflow_budgets() -> list[int]:
    source = WORKFLOW.read_text(encoding="utf-8")
    match = re.search(r"(?m)^      time_budget_seconds:\s*\n((?:        [^\n]*\n){1,12})", source)
    if not match:
        raise ValueError("budget field missing")
    choice = re.search(r"(?m)^        options:\s*\[([^\]]+)\]", match.group(1))
    if not choice:
        raise ValueError("workflow choices missing")
    options = [int(x) for x in re.findall(r'"([1-9][0-9]*)"', choice.group(1))]
    if not options or options != sorted(set(options)) or options[-1] > 86400:
        raise ValueError("invalid workflow choices")
    return options


def normalize(raw: object) -> int:
    value = str(raw or "").strip()
    if not re.fullmatch(r"[1-9][0-9]{0,4}", value):
        raise ValueError("invalid positive budget")
    choices = workflow_budgets()
    requested = int(value)
    if requested > choices[-1]:
        raise ValueError("requested seconds above maximum workflow choice")
    allowed = [x for x in choices if x <= requested]
    if not allowed:
        raise ValueError("no admissible budget at or below requested seconds")
    return allowed[-1]


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError("exactly one budget argument required")
        print(normalize(sys.argv[1]))
    except (ValueError, OSError) as exc:
        print(f"Fast dispatch budget rejected: {exc}", file=sys.stderr)
        raise SystemExit(2)
