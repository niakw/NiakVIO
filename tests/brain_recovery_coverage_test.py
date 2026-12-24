#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build_brain_recovery_coverage.py"
spec = importlib.util.spec_from_file_location("build_brain_recovery_coverage_test", SCRIPT)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

report = mod.build()
summary = report["summary"]
census = json.loads((ROOT / "automation" / "provider-census-status.json").read_text(encoding="utf-8"))
disabled_queue = json.loads((ROOT / "automation" / "provider-disabled-recovery-queue.json").read_text(encoding="utf-8"))
committed = json.loads((ROOT / "automation" / "provider-brain-recovery-coverage.json").read_text(encoding="utf-8"))
assert report == committed, "committed Brain recovery coverage snapshot must match current census inputs"
assert report["publicationAuthority"] is False
assert report["sourceRunId"] == str(census.get("runId") or "")
assert report["sourceTriggerSha"] == str(census.get("triggerSha") or "")
rows_by_provider = {
    mod.norm(row.get("provider")): row
    for row in census.get("providers") or []
    if isinstance(row, dict) and mod.norm(row.get("provider"))
}
expected_active = {
    provider
    for provider in mod.active_providers()
    if str((rows_by_provider.get(provider) or {}).get("status") or "NO PROOF").strip().upper() != "FULL OK"
}
expected_disabled = {
    mod.norm(row.get("provider"))
    for row in disabled_queue.get("providers") or []
    if isinstance(row, dict) and mod.norm(row.get("provider"))
}
assert expected_active, "current active coverage must not be empty"
assert expected_disabled, "current disabled recovery queue must not be empty"
assert summary["activeInProgressCount"] == len(expected_active), summary
assert summary["activeCoveredCount"] == len(expected_active), summary
assert summary["disabledReviewCount"] == len(expected_disabled), summary
assert summary["disabledCoveredCount"] == len(expected_disabled), summary
assert summary["activeUncovered"] == [], summary["activeUncovered"]
assert summary["disabledUncovered"] == [], summary["disabledUncovered"]
assert summary["disabledWithHubCount"] == sum(1 for row in report["disabledReview"] if row["hasHub"]), summary
assert summary["disabledWithoutHubCount"] == sum(1 for row in report["disabledReview"] if not row["hasHub"]), summary
assert summary["disabledWithoutHub"] == sorted(row["provider"] for row in report["disabledReview"] if not row["hasHub"])
assert all(row["reactivationAllowed"] is row["hasHub"] for row in report["disabledReview"])

active = {row["provider"]: row for row in report["activeInProgress"]}
assert active["french-manga"]["lane"] == "REMAT_TEST", active["french-manga"]
assert active["flixer"]["lane"] == "BRAIN_LEARNING", active["flixer"]
assert any(row["lane"] == "CORE_CLIENT_LEARNING" for row in report["activeInProgress"])
if "cinemabz" in active:
    assert active["cinemabz"]["lane"] == "CORE_CLIENT_LEARNING", active["cinemabz"]
assert all(row["lane"] in {"BRAIN_LEARNING", "CORE_CLIENT_LEARNING", "REMAT_TEST"} for row in report["activeInProgress"])
assert all(row["workflow"] == "brain-disabled-recovery-lab.yml" for row in report["disabledReview"])

queue_spec = importlib.util.spec_from_file_location(
    "brain_learning_owner_coverage_test", ROOT / "scripts" / "run_brain_learning_queue.py"
)
assert queue_spec and queue_spec.loader
queue_mod = importlib.util.module_from_spec(queue_spec)
queue_spec.loader.exec_module(queue_mod)
batch = json.loads((ROOT / "automation" / "provider-repair-batch-plan-latest.json").read_text(encoding="utf-8"))
owned, _authority = queue_mod.brain_owned_current_repair_providers(batch, census)
brain_lane = {row["provider"] for row in report["activeInProgress"] if row["lane"] == "BRAIN_LEARNING"}
assert brain_lane <= set(owned), sorted(brain_lane - set(owned))
assert len(owned) == len(brain_lane), (len(owned), len(brain_lane))

print(
    f"Brain recovery coverage contract passed: {summary['activeInProgressCount']} active "
    f"+ {summary['disabledReviewCount']} disabled review"
)
