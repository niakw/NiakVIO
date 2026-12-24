#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from provider_hub_gate import provider_hub_status

SCRIPT = ROOT / "scripts" / "select_disabled_recovery_targets.py"
spec = importlib.util.spec_from_file_location("select_disabled_recovery_targets_test", SCRIPT)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

queue = ROOT / "automation" / "provider-disabled-recovery-queue.json"
queue_doc = json.loads(queue.read_text(encoding="utf-8"))
queue_rows = [row for row in queue_doc.get("providers") or [] if isinstance(row, dict)]
eligible_count = len(queue_rows)
assert eligible_count >= 2, queue_doc
hub_map = json.loads((ROOT / "provider-hubs.json").read_text(encoding="utf-8")).get("providers") or {}
with_hub = sum(
    1 for row in queue_rows
    if provider_hub_status(
        hub_map,
        str(row.get("provider") or "").strip().casefold().replace("_", "-"),
    )["hasHub"]
)
report = mod.build(queue, limit=1)
assert report["proofAuthority"] is False
assert report["executionAuthority"] is False
assert report["publicationAuthority"] is False
assert report["queueEligibleCount"] == eligible_count, report
assert report["completedCount"] == 0
assert report["remainingCount"] == eligible_count
assert report["remainingWithHubCount"] == with_hub, report
first = report["selected"][0]["provider"]
assert first, report
assert report["selected"][0]["hasHub"] is True
assert report["selected"][0]["reactivationAllowed"] is True
hub_wave = mod.build(queue, limit=6)
assert len(hub_wave["selected"]) == min(6, eligible_count)
if with_hub >= 6:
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
    assert after["remainingCount"] == eligible_count - 1, after
    selected = [row["provider"] for row in after["selected"]]
    assert first not in selected
    assert len(selected) == 2
    excluded = mod.build(queue, completed_paths=[completed], exclude={selected[0]}, limit=1)
    assert excluded["remainingCount"] == eligible_count - 2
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
