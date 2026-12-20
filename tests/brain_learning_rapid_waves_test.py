#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("family_planner_rapid_test", ROOT / "scripts/plan_learning_family_dispatch.py")
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

plan = {
    "sourceRunId": "r1",
    "groups": [
        {
            "groupId": "family-a",
            "repairScope": "learning",
            "capabilityStrategy": "html_scraper",
            "runtimeFamilySignature": "html_scraper",
            "providers": ["a", "b"],
        },
        {
            "groupId": "family-b",
            "repairScope": "learning",
            "capabilityStrategy": "html_scraper",
            "runtimeFamilySignature": "html_scraper",
            "providers": ["c", "d"],
        },
    ],
}
status = {
    "runId": "r1",
    "providers": [
        {"provider": provider, "status": "NO PROOF", "evidenceDepth": ["movie=lookup_only"]}
        for provider in ("a", "b", "c", "d")
    ],
}
first = mod.plan(["a", "b", "c", "d"], plan, status, max_cohorts=2, isolate_unverified=True)
assert len(first["selectedProviders"]) == 2, first
second = mod.plan(
    ["a", "b", "c", "d"], plan, status,
    max_cohorts=2, isolate_unverified=True,
    exclude_providers=first["selectedProviders"],
)
assert set(second["selectedProviders"]).isdisjoint(first["selectedProviders"]), second
assert len(second["selectedProviders"]) == 2, second

planner_source = (ROOT / "scripts/plan_learning_family_dispatch.py").read_text(encoding="utf-8")
dispatch_source = (ROOT / "scripts/dispatch_learning_family_cohorts.sh").read_text(encoding="utf-8")
backfill_source = (ROOT / "scripts/dispatch_learning_backfill_waves.sh").read_text(encoding="utf-8")
autopilot = (ROOT / ".github/workflows/provider-brain-autopilot.yml").read_text(encoding="utf-8")
assert "--exclude" in planner_source
assert 'planner_args+=(--exclude "$EXCLUDE_CSV")' in dispatch_source
assert "dispatch_learning_family_cohorts.sh" in backfill_source
assert "FIELD_BRAIN_RAPID_LEARNING_WAVE" in backfill_source
assert "dispatch_learning_backfill_waves.sh" in autopilot
assert "RAPID_MAX_WAVES=6" in autopilot
assert "MAX_COHORTS=8" in autopilot
syntax = subprocess.run(
    ["bash", "-n", str(ROOT / "scripts/dispatch_learning_backfill_waves.sh")],
    text=True, capture_output=True, check=False,
)
assert syntax.returncode == 0, syntax.stderr
print("Brain rapid Learning wave contract passed")
