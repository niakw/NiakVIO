#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
workflow = (ROOT / ".github/workflows/provider-waf-browser-session.yml").read_text(encoding="utf-8")

required = [
    "scripts/render_provider_census_status_from_state.py",
    "--status automation/provider-census-status.json",
    "--output PROVIDER_CENSUS_STATUS.md",
    "automation/provider-repair-batch-plan-latest.json \\",
    "scripts/build_provider_execution_plan.py",
    "scripts/build_brain_recovery_coverage.py",
    "--output automation/provider-brain-recovery-coverage.json",
    "PROVIDER_CENSUS_STATUS.md",
]

for needle in required:
    assert needle in workflow, f"missing WAF census Markdown sync contract: {needle}"

merge_pos = workflow.index("scripts/merge_waf_census_transport.py")
render_pos = workflow.index("scripts/render_provider_census_status_from_state.py", merge_pos)
git_add_pos = workflow.index("git add", render_pos)
markdown_add_pos = workflow.index("PROVIDER_CENSUS_STATUS.md", git_add_pos)
assert merge_pos < render_pos < git_add_pos < markdown_add_pos
plan_pos = workflow.index("scripts/build_provider_execution_plan.py", merge_pos)
coverage_pos = workflow.index("scripts/build_brain_recovery_coverage.py", plan_pos)
assert merge_pos < plan_pos < coverage_pos < render_pos
persist_add = workflow[git_add_pos:markdown_add_pos]
assert "automation/provider-execution-plan-latest.json" in persist_add
assert "automation/provider-brain-recovery-coverage.json" in persist_add

print("provider WAF census Markdown synchronization contract passed")

state_renderer=(ROOT/"scripts/render_provider_census_status_from_state.py").read_text(encoding="utf-8")
assert "Residential probe" in state_renderer
assert "⚠️ unavailable · GitHub-only" in state_renderer
assert "residentialExitNodeEvidence" in state_renderer
assert "residentialExitNodeLastAttempt" in state_renderer
assert "unavailable on latest attempt" in state_renderer

assert "Residential replay" in state_renderer
assert "residentialProviderReplayClass" in state_renderer
assert "Network differential" in state_renderer
assert "networkDifferentialClass" in state_renderer

assert "Authority" in state_renderer
assert "lifecycleDisabledQueue" in state_renderer
assert "authorityRediscoveryQueue" in state_renderer
assert "authorityRepairEligible" in state_renderer
assert "--authority-status automation/provider-authority-status.json" in workflow

# Canonical census interpretation owns status generation. Changing that renderer
# must not launch a transport-only writer against an older persisted schema.
assert "'scripts/render_provider_census_status.py'" not in workflow
assert "'tests/provider_census_status_markdown_test.py'" not in workflow
assert "FIELD_WAF_CENSUS_BASE_NOT_READY authority_schema_v3_required" in workflow
assert 'assert int(state.get("schemaVersion") or 0) >= 3' in workflow
assert '"authorityRepairEligible" in row and "authorityAction" in row' in workflow

# Transport overlay writer is explicit: manual dispatch or the dedicated trigger
# path only. Generic code/test pushes must not start it.
assert "workflow_dispatch:" in workflow
header=workflow.split("permissions:",1)[0]
assert "\n  push:" in header
assert "'.github/triggers/provider-waf-browser-session'" in header
