#!/usr/bin/env python3
"""The five Deep budget misses must not launch another 40-provider sweep."""
from pathlib import Path
import re
ROOT=Path(__file__).resolve().parents[1]
workflow=(ROOT/".github/workflows/brain-five-audit-gaps-retry.yml").read_text(encoding="utf-8")
handoff=(ROOT/".github/workflows/provider-repair-learn-handoff.yml").read_text(encoding="utf-8")
assert workflow.count('providers: "')==2
cohorts=[row.split() for row in re.findall(r'providers: "([^"]+)"',workflow)]
expected={"67movies","rivestream-ru","overlook","fexini","reanime-to"}
assert len(cohorts)==2 and len(cohorts[0])==2 and len(cohorts[1])==3
assert set(sum(cohorts,[]))==expected
assert "max-parallel: 2" in workflow
assert "--current-audit-cohort" in workflow
assert "--source-proof-report automation/provider-repair-fast-targeted.json" in workflow
assert "--max-rounds-per-batch 2" in workflow
assert "--time-budget-seconds 1650" in workflow
assert "git restore --source=HEAD --worktree" in workflow
assert "provider-repair-" in workflow
assert "publication=false" in workflow
assert "BRAIN - Five Audit Gaps Deep Replay" in handoff
assert "Import executed parallel Brain negatives from exact completed source" in handoff
assert "Parallel Repair source must be completed" in handoff
assert ".github/workflows/brain-five-audit-gaps-retry.yml" in workflow
assert "cancel-in-progress: false" in workflow
for forbidden in ("git push", "gh pr create", "run_provider_repair_pipeline_v6.py", "materialize_provider_v3_all.py"):
    assert forbidden not in workflow
print("FIELD_TEST_BRAIN_FIVE_AUDIT_GAPS cohorts=2 providers=5 all_previous_budget_misses=true current_source=true replay_memory=true publication=false")
