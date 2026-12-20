#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build_brain_recovery_coverage.py"
spec = importlib.util.spec_from_file_location("build_brain_recovery_coverage_test", SCRIPT)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

report = mod.build()
summary = report["summary"]
assert report["publicationAuthority"] is False
assert summary["activeInProgressCount"] == 49, summary
assert summary["activeCoveredCount"] == 49, summary
assert summary["disabledReviewCount"] == 26, summary
assert summary["disabledCoveredCount"] == 26, summary
assert summary["activeUncovered"] == [], summary["activeUncovered"]
assert summary["disabledUncovered"] == [], summary["disabledUncovered"]
assert summary["disabledWithHubCount"] == 17, summary
assert summary["disabledWithoutHubCount"] == 9, summary
assert all(row["reactivationAllowed"] is row["hasHub"] for row in report["disabledReview"])

active = {row["provider"]: row for row in report["activeInProgress"]}
assert active["french-manga"]["lane"] == "REMAT_TEST", active["french-manga"]
assert active["flixer"]["lane"] == "BRAIN_LEARNING", active["flixer"]
assert active["cinemabz"]["lane"] == "CORE_CLIENT_LEARNING", active["cinemabz"]
assert all(row["workflow"] == "brain-disabled-recovery-lab.yml" for row in report["disabledReview"])

import json
queue_spec = importlib.util.spec_from_file_location(
    "brain_learning_owner_coverage_test", ROOT / "scripts" / "run_brain_learning_queue.py"
)
assert queue_spec and queue_spec.loader
queue_mod = importlib.util.module_from_spec(queue_spec)
queue_spec.loader.exec_module(queue_mod)
census = json.loads((ROOT / "automation" / "provider-census-status.json").read_text(encoding="utf-8"))
batch = json.loads((ROOT / "automation" / "provider-repair-batch-plan-latest.json").read_text(encoding="utf-8"))
owned, _authority = queue_mod.brain_owned_current_repair_providers(batch, census)
brain_lane = {row["provider"] for row in report["activeInProgress"] if row["lane"] == "BRAIN_LEARNING"}
assert brain_lane <= set(owned), sorted(brain_lane - set(owned))
assert len(owned) == len(brain_lane) == 36, (len(owned), len(brain_lane))

print("Brain recovery coverage contract passed: 49 active + 26 disabled review")
