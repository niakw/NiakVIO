#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = (ROOT / ".github/workflows/disabled-recovery-artifact-ingest.yml").read_text(encoding="utf-8")
GATE = (ROOT / ".github/workflows/github-actions-gate.yml").read_text(encoding="utf-8")
INGEST = (ROOT / "scripts/ingest_disabled_recovery_artifact.py").read_text(encoding="utf-8")

assert "name: BRAIN - Disabled Recovery Artifact Ingest" in WORKFLOW
assert 'workflows: ["BRAIN - Disabled Provider Recovery Lab"]' in WORKFLOW
assert "types: [completed]" in WORKFLOW
assert "github.event.workflow_run.head_repository.full_name == github.repository" in WORKFLOW
assert "workflow_dispatch:" in WORKFLOW and "run_id:" in WORKFLOW
assert "contents: write" in WORKFLOW and "actions: read" in WORKFLOW
assert "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1" in WORKFLOW
assert "group: niakvio-disabled-recovery-artifact-ingest-${{ github.event.workflow_run.id || inputs.run_id }}" in WORKFLOW
assert "cancel-in-progress: false" in WORKFLOW
assert "git rebase origin/main" in WORKFLOW
assert "git checkout --ours" in WORKFLOW
assert "--expected-artifact-digest \"$ARTIFACT_DIGEST\"" in WORKFLOW
assert "gh api \"repos/$GITHUB_REPOSITORY/actions/runs/$run_id/artifacts?per_page=100\"" in WORKFLOW
assert "sha256sum" in WORKFLOW
assert "--expected-artifact-digest \"$ARTIFACT_DIGEST\"" in WORKFLOW
assert "scripts/ingest_disabled_recovery_artifact.py" in WORKFLOW
assert "--apply" in WORKFLOW
assert "scripts/build_disabled_providers_dashboard.py" in WORKFLOW
assert "scripts/audit_disabled_recovery_queue.py" in WORKFLOW
assert "scripts/plan_disabled_recovery_historical_closure.py" in WORKFLOW
assert "automation/disabled-recovery-observations.json" in WORKFLOW
assert "automation/disabled-providers-dashboard.json" in WORKFLOW
assert "docs/DISABLED_PROVIDERS_DASHBOARD.md" in WORKFLOW
assert "automation/disabled-recovery-queue-audit.json" in WORKFLOW
assert "git push origin HEAD:main" in WORKFLOW
for forbidden in (
    "provider-overrides.json \\\n            provider_catalog.json",
    "git add provider",
    "--publication-authority",
    "proofAuthority=true",
):
    assert forbidden not in WORKFLOW
non_publishing = WORKFLOW.split("Prove automation stayed non-publishing", 1)[1].split("      - name:", 1)[0]
assert "git diff --exit-code" in non_publishing
for path in ("manifest.json", "vf/manifest.json", "provider-overrides.json", "PROVENANCE.json", "provider_catalog.json", "providers", "provider-disabled"):
    assert path in non_publishing, path
commit_block = WORKFLOW.split("Commit and push observations plus dashboard", 1)[1].split("      - name:", 1)[0]
for path in (
    "automation/disabled-recovery-observations.json",
    "automation/disabled-providers-dashboard.json",
    "docs/DISABLED_PROVIDERS_DASHBOARD.md",
    "automation/disabled-recovery-queue-audit.json",
    "docs/DISABLED_RECOVERY_QUEUE_AUDIT_2026-12-25.md",
    "automation/disabled-recovery-historical-closure.json",
    "docs/BRAIN_DISABLED_RECOVERY_HISTORICAL_CLOSURE_2026-12-25.md",
):
    assert path in commit_block, path
assert "git add" in commit_block and "git push origin HEAD:main" in commit_block
assert "for attempt in 1 2 3 4 5 6" in commit_block
assert "git commit --amend --no-edit" in commit_block
assert "--expected-artifact-digest" in INGEST
assert "artifact zip digest does not match expected digest" in INGEST
for test_name in (
    "disabled_recovery_artifact_ingest_test.py",
    "disabled_recovery_artifact_ingest_workflow_test.py",
    "disabled_recovery_observation_only_test.py",
    "disabled_recovery_outcome_proof_test.py",
    "disabled_recovery_real_artifacts_regression_test.py",
    "wookafr_current_runtime_resolve_seeds_test.py",
    "brain_learning_no_change_stop_test.py",
):
    assert f"python3 tests/{test_name}" in GATE, test_name

print("Disabled recovery artifact ingest workflow tests passed")
