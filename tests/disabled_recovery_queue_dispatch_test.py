#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "select_disabled_recovery_targets.py"
spec = importlib.util.spec_from_file_location("select_disabled_recovery_targets_test", SCRIPT)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

queue = ROOT / "automation" / "provider-disabled-recovery-queue.json"
report = mod.build(queue, limit=1)
assert report["proofAuthority"] is False
assert report["executionAuthority"] is False
assert report["publicationAuthority"] is False
assert report["queueEligibleCount"] == 25, report
assert report["completedCount"] == 0
assert report["remainingCount"] == 25
assert report["remainingWithHubCount"] == 16, report
first = report["selected"][0]["provider"]
assert first, report
assert report["selected"][0]["hasHub"] is True
assert report["selected"][0]["reactivationAllowed"] is True
hub_wave = mod.build(queue, limit=6)
assert len(hub_wave["selected"]) == 6
assert all(row["hasHub"] is True for row in hub_wave["selected"])
assert hub_wave["selected"][0]["provider"] == first

with tempfile.TemporaryDirectory() as tmp:
    completed = Path(tmp) / "completed.txt"
    completed.write_text(
        f"brain-disabled-recovery-{first}-50500000001\n"
        "brain-disabled-recovery-not-a-real-artifact\n",
        encoding="utf-8",
    )
    after = mod.build(queue, completed_paths=[completed], limit=2)
    assert after["completedCount"] == 1, after
    assert after["remainingCount"] == 24, after
    selected = [row["provider"] for row in after["selected"]]
    assert first not in selected
    assert len(selected) == 2
    excluded = mod.build(queue, completed_paths=[completed], exclude={selected[0]}, limit=1)
    assert excluded["remainingCount"] == 23
    assert excluded["selected"][0]["provider"] != selected[0]

workflow = (ROOT / ".github/workflows/brain-disabled-recovery-queue.yml").read_text(encoding="utf-8")
for needle in (
    "scripts/select_disabled_recovery_targets.py",
    "disabled-recovery-artifacts.tsv",
    "FIELD_DISABLED_RECOVERY_QUEUE_EPOCH",
    "brain-disabled-recovery-lab.yml",
    "-f provider=\"$target\"",
    "steps.select.outputs.count != '0'",
    "FIELD_DISABLED_RECOVERY_QUEUE_WAVE",
    "action=defer",
    "GH_TOKEN: ${{ github.token }}",
    "actions: write",
    "workflow_run:",
    "BRAIN - Disabled Provider Recovery Lab",
    "github.event.workflow_run.head_repository.full_name == github.repository",
):
    assert needle in workflow, needle
lab = (ROOT / ".github/workflows/brain-disabled-recovery-lab.yml").read_text(encoding="utf-8")
assert "run-name: BRAIN - Disabled Provider Recovery Lab" in lab
assert "group: niakvio-brain-disabled-recovery-lab-$" in lab
assert "cancel-in-progress: true" in lab
for needle in (
    "actions: write",
    "Continue disabled recovery queue",
    "gh workflow run brain-disabled-recovery-queue.yml",
    "FIELD_DISABLED_RECOVERY_QUEUE_RELAY",
    "-f limit=6",
):
    assert needle in lab, needle
assert "publicationAuthority" not in json.dumps(report) or report["publicationAuthority"] is False

print("Disabled recovery queue dispatch contract passed")
