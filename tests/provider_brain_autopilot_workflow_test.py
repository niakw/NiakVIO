#!/usr/bin/env python3
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
autopilot = (ROOT / ".github/workflows/provider-brain-autopilot.yml").read_text(encoding="utf-8")
retest = (ROOT / ".github/workflows/provider-retest.yml").read_text(encoding="utf-8")
fast = (ROOT / ".github/workflows/provider-fast-repair.yml").read_text(encoding="utf-8")
remat = (ROOT / ".github/workflows/provider-remat-test.yml").read_text(encoding="utf-8")
learn = (ROOT / ".github/workflows/brain-learning-lab.yml").read_text(encoding="utf-8")
waf = (ROOT / ".github/workflows/provider-waf-browser-session.yml").read_text(encoding="utf-8")
census = (ROOT / ".github/workflows/provider-census-sharded.yml").read_text(encoding="utf-8")
workflow_gate = (ROOT / ".github/workflows/github-actions-gate.yml").read_text(encoding="utf-8")
phase = json.loads((ROOT / "automation/execution-phase.json").read_text(encoding="utf-8"))

for required in (
    "scripts/build_provider_execution_plan.py",
    "provider-remat-test.yml",
    "provider-fast-repair.yml",
    "CORE_CLIENT_LEARNING",
    "provider-waf-browser-session.yml",
    "scripts/dispatch_learning_family_cohorts.sh",
    "Provider Census - Sharded",
):
    assert required in autopilot, required

# Learning debt is dispatched immediately as one oracle per causal family.
assert "bash scripts/dispatch_learning_family_cohorts.sh" in autopilot
assert 'ELIGIBLE_CSV="$LEARNING"' in autopilot
assert 'LEARNING_SELECTION="$RUNNER_TEMP/autopilot-learning-selection.json"' in autopilot
assert 'PUBLISH_PROPOSAL="$publish_proposal"' in autopilot
assert 'MAX_COHORTS=8' in autopilot
assert "budget_minutes=90" in autopilot
assert 'FORCE_MODE: ${{ steps.plan.outputs.force }}' in autopilot
assert 'publish_proposal="true"' not in autopilot
assert 'publish_proposal="false"' in autopilot
assert 'args+=(-f architecture_force=true)' in autopilot
assert 'force=$FORCE_MODE' in autopilot
assert 'provider-brain-autopilot.json' in autopilot
assert "contents: read" in autopilot
assert "workflow_run:" in autopilot
assert "github.event.workflow_run.conclusion == 'success'" in autopilot
push_block = autopilot[autopilot.index("  push:"):autopilot.index("\npermissions:")]
assert "'.github/triggers/provider-brain-autopilot.json'" in push_block
for forbidden_push in (
    "scripts/run_provider_brain_repair.py",
    "scripts/build_provider_repair_batch_plan.py",
    "scripts/build_provider_execution_plan.py",
    "automation/provider-census-status.json",
    "scripts/brain_layers/**",
):
    assert forbidden_push not in push_block, forbidden_push
assert "steps.plan.outputs.suppress != 'true'" not in autopilot
assert 'trigger_mode=str(trigger.get("mode")' in autopilot
assert 'explicit_force=trigger_mode=="force" and event_name=="push"' in autopilot
assert 'stale_force_ignored=trigger_mode=="force" and event_name!="push"' in autopilot
assert 'print("suppress=false")' in autopilot
assert 'print("stale_force_ignored="+("true" if stale_force_ignored else "false"))' in autopilot
assert "FIELD_PROVIDER_AUTOPILOT_STALE_FORCE" in autopilot
assert "brain-learning/proposals:engine_v2/learning/dispatch-ledger.json" in autopilot
assert "FIELD_PROVIDER_AUTOPILOT_DISPATCH_LEDGER source=brain-learning/proposals" in autopilot
assert "main-migration-fallback" in autopilot
assert "force-is-explicit-event-scoped" in autopilot
assert "contents: write" not in autopilot
assert "git add " not in autopilot
assert "git push origin HEAD:main" not in autopilot
assert "manual-low-priority-not-brain-critical" in autopilot
assert "gh workflow run domain-refresh.yml" not in autopilot

assert phase.get("phase") in {"brain_repair_pilot", "brain_group_repair"}, phase
if phase.get("phase") == "brain_group_repair":
    assert phase.get("automatic_brain_repair") is False, phase
    assert phase.get("automatic_brain_learning") is False, phase
    assert phase.get("targeted_brain_repair") is True, phase
    assert phase.get("targeted_brain_learning") is True, phase
assert phase.get("automatic_brain_repair") is False, phase
assert phase.get("automatic_brain_learning") is False, phase
assert phase.get("checkpoint_required_before_brain") is False, phase
assert "automation/execution-phase.json" in autopilot
assert "FIELD_PROVIDER_AUTOPILOT_PHASE_GATE" in autopilot
assert 'FAST=""' in autopilot
assert 'LEARNING=""' in autopilot
assert 'automatic_brain_repair' in autopilot
assert 'automatic_brain_learning' in autopilot
assert 'targeted_brain_repair' in autopilot
assert 'targeted_brain_learning' in autopilot
assert 'checkpoint_required_before_brain' in autopilot
assert 'targeted_repair_allowed=true' in autopilot
assert 'targeted_learning_allowed=true' in autopilot
assert 'fast_repair=targeted-allowed' in autopilot
assert 'brain_learning=targeted-allowed' in autopilot
phase_block = autopilot[autopilot.index("phase_file=automation/execution-phase.json"):autopilot.index('git fetch --quiet origin main', autopilot.index("phase_file=automation/execution-phase.json"))]
assert "python -c" in phase_block
assert "python - <<'PY'" not in phase_block
assert '      - "automation/execution-phase.json"' in workflow_gate

# It may still refresh WAF/native transport evidence for harness debt.
harness_start = autopilot.index('if [ -n "$HARNESS" ]; then')
harness_block = autopilot[harness_start:autopilot.index("      - uses: actions/upload-artifact@", harness_start)]
assert "provider-waf-browser-session.yml" in harness_block
assert "ordered=[]" in harness_block
assert "range(0,len(ordered),12)" in harness_block
assert "family=[]" not in harness_block
assert "FIELD_PROVIDER_AUTOPILOT_TRANSPORT_COHORT" in harness_block
assert "owner=causal-client-transport" in harness_block
assert "architecture_learning=false" in harness_block
assert "provider-waf-transport-target-{0}" in waf
assert "github.run_id" in waf
assert "github.event_name != 'workflow_dispatch'" in waf
assert 'targeted WAF cohort is capped at 12' in waf
assert "provider-waf-cohort-evidence.json" in waf
assert "--previous /tmp/provider-waf-durable-latest.json" in waf
assert "--current /tmp/provider-waf-cohort-evidence.json" in waf
assert "merge_waf_latest_evidence.py" in waf

learning_start = autopilot.index('if [ -n "$LEARNING" ]; then', autopilot.index("# Learning debt"))
learning_block = autopilot[learning_start:harness_start]
assert "dispatch_learning_family_cohorts.sh" in learning_block
assert 'publish_proposal="false"' in learning_block
assert 'ELIGIBLE_CSV="$LEARNING"' in learning_block
assert 'LEARNING_SELECTION="$RUNNER_TEMP/autopilot-learning-selection.json"' in learning_block
assert 'PUBLISH_PROPOSAL="$publish_proposal"' in learning_block
assert "MAX_COHORTS=8" in learning_block
assert "immediate=true" in learning_block
assert "budget_minutes=90" in learning_block
assert "owner=parallel-family-learning" in learning_block
assert "if lane_busy brain-learning-lab.yml; then" not in learning_block

# A current causal plan is mandatory.
for required in (
    'git fetch --quiet origin main',
    'remote_main="$(git rev-parse origin/main)"',
    'if [ "$remote_main" != "$GITHUB_SHA" ]; then',
    "FIELD_PROVIDER_AUTOPILOT_STALE",
):
    assert required in autopilot, required

# Retest routes through Autopilot, not directly to Fast Repair.
chain = retest.split("Launch causal Brain Autopilot when requested", 1)[1]
assert "provider-brain-autopilot.yml" in chain
assert "gh workflow run provider-fast-repair.yml" not in chain

for source in (fast, remat):
    assert "target_providers:" in source
    assert "DISPATCH_PROVIDERS" in source

assert '-f waves=1 -f time_budget_seconds=1200 -f max_rounds_per_batch=3' in autopilot
assert 'if [ "$FORCE_MODE" = "true" ]; then args+=(-f architecture_force=true); fi' in autopilot
assert 'owner=parallel-family-learning' in fast
assert 'dispatch_learning_family_cohorts.sh' in fast
assert 'MAX_COHORTS=8' in fast
fast_learning_start = fast.index("record_learning_debt()")
fast_learning_end = fast.index("git fetch --quiet origin main", fast_learning_start)
fast_learning_block = fast[fast_learning_start:fast_learning_end]
assert 'publish_proposal="true"' not in fast_learning_block
assert fast_learning_block.count('publish_proposal="false"') == 1
assert 'dispatch_learning_family_cohorts.sh' in fast
assert 'publish_proposal="false"' in fast
assert 'PUBLISH_PROPOSAL="$publish_proposal"' in fast
assert 'architecture_force=$force_mode' in fast
assert 'default: "1200"' in fast
assert 'DISPATCH_MAX_ROUNDS: ${{ inputs.max_rounds_per_batch || \'3\' }}' in fast
assert 'max_rounds="${DISPATCH_MAX_ROUNDS:-3}"' in fast
assert fast.count("d.get('maxRoundsPerBatch') or 3") == 2
assert 'max_rounds="${vals[2]:-3}"' in fast
assert "python tests/brain_exploration_chain_test.py" in fast
fast_py = (ROOT / "scripts/run_provider_fast_repair.py").read_text(encoding="utf-8")
assert 'parser.add_argument("--max-rounds-per-batch", type=int, default=3)' in fast_py
# Fast delegates family-aware Learning dispatch to its isolated helper.
# Require the actual target-provider handoff at that boundary, not a removed
# inline workflow command from the previous serial implementation.
assert 'ELIGIBLE_CSV="$eligible_csv"' in fast
dispatch = (ROOT / "scripts/dispatch_learning_family_cohorts.sh").read_text(encoding="utf-8")
assert 'gh workflow run brain-learning-lab.yml "${args[@]}"' in dispatch
assert '-f target_providers="$cohort_filter"' in dispatch
assert '-f slot_remaining_minutes=90' in dispatch
assert 'PUBLISH_PROPOSAL="${PUBLISH_PROPOSAL:-false}"' in dispatch
assert 'MAX_COHORTS="${MAX_COHORTS:-8}"' in dispatch
assert 'family_deferred=' in dispatch
assert 'complete-cloud-convergence:' in learn
assert 'group: niakvio-brain-cloud-convergence-main' in learn
assert 'cancel-in-progress: false' in learn
assert '--workflow brain-learning-lab.yml' in learn
assert '--json databaseId,status' in learn
assert 'FIELD_BRAIN_CLOUD_CONVERGENCE deferred=census active_learning=' in learn
assert 'FIELD_BRAIN_CLOUD_CONVERGENCE next=census active_learning=0' in learn
assert '-f scope=unresolved -f persist=true' in learn
assert '-f architecture_force="$ARCHITECTURE_FORCE"' in learn
assert 'FIELD_SHARDED_CENSUS_LIFECYCLE event_driven=false' in census
assert 'trigger=workflow_dispatch' in census
assert 'gh workflow run provider-disabled-lifecycle.yml' in census
assert 'gh workflow run provider-brain-autopilot.yml' not in census

print("provider Brain Autopilot cloud convergence contract passed")

trigger = json.loads((ROOT / ".github/triggers/provider-brain-autopilot.json").read_text(encoding="utf-8"))
assert trigger.get("mode") in {"auto", "force"}, trigger

# A persisted FORCE trigger is state, not an execution lease. Workflow-run
# convergence must ignore it and continue the ordinary current-census plan.
assert "force-requires-new-explicit-trigger" not in autopilot
assert "bounded_force_suppressed" not in autopilot
assert "if: ${{ inputs.dry_run != true }}" in autopilot

# In-flight lane protection is an operational guard, not a provider proof or
# atomic cross-workflow reservation. Keep the existing causal fingerprint gate.
assert "cancel-in-progress: false" in autopilot
assert "cancel-in-progress: true" not in autopilot
assert "FIELD_PROVIDER_AUTOPILOT_INFLIGHT_QUERY_ERROR" in autopilot
assert "python tests/provider_brain_autopilot_workflow_test.py" in autopilot
for lane in (
    "provider-remat-test.yml",
    "provider-fast-repair.yml",
):
    assert f"if lane_busy {lane}; then" in autopilot, lane
assert "if lane_busy provider-waf-browser-session.yml; then" not in autopilot
assert "if lane_busy domain-refresh.yml; then" not in autopilot
assert "if lane_busy brain-learning-lab.yml; then" not in autopilot

# Execute only the extracted shell guard with a stubbed GitHub CLI. No real
# GitHub API call or provider workflow is made by this regression test.
import os
import subprocess

start = autopilot.index("          lane_busy() {")
end = autopilot.index("          # Domain rediscovery is no longer on the Brain critical path.", start)
function = "\n".join(line[10:] for line in autopilot[start:end].splitlines())
stub = r'''
gh() {
  [ "$1" = api ] || return 7
  if [[ "$2" == *"status=${MOCK_FAIL_STATUS}"* ]] && [ "$MOCK_FAIL_STATUS" != none ]; then
    return 7
  fi
  if [[ "$2" == *"status=${MOCK_ACTIVE_STATUS}"* ]] && [ "$MOCK_ACTIVE_STATUS" != none ]; then
    printf '%s\n' "$MOCK_COUNT"
  else
    printf '0\n'
  fi
}
'''
for active, count, failure, expected in (
    ("none", "0", "none", "idle"),
    ("queued", "1", "none", "busy"),
    ("in_progress", "2", "none", "busy"),
    ("waiting", "1", "none", "busy"),
    ("pending", "1", "none", "busy"),
    ("requested", "1", "none", "busy"),
    ("queued", "invalid", "none", "busy"),
    ("none", "0", "in_progress", "busy"),
):
    script = "set -euo pipefail\n" + stub + function + "\n" + (
        "if lane_busy brain-learning-lab.yml; then echo busy; else echo idle; fi\n"
    )
    env = {**os.environ, "GITHUB_REPOSITORY": "niakw/NiakVIO",
           "MOCK_ACTIVE_STATUS": active, "MOCK_COUNT": count,
           "MOCK_FAIL_STATUS": failure}
    result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True)
    assert result.returncode == 0, (active, failure, result.stderr)
    assert result.stdout.strip().splitlines()[-1] == expected, (active, failure, result.stdout)

# The causal execution planner already rejects multiple owner lanes for one
# provider. A non-empty DOMAIN_REFRESH cohort must therefore not globally
# suppress a disjoint FAST_REPAIR cohort.
fast_dispatch_start = autopilot.index('if [ -n "$FAST" ]; then')
fast_dispatch_end = autopilot.index("# Learning debt", fast_dispatch_start)
fast_dispatch_block = autopilot[fast_dispatch_start:fast_dispatch_end]
assert '[ -z "$DOMAIN" ]' not in fast_dispatch_block
assert "targeted-domain-publication-in-flight" not in fast_dispatch_block
assert "provider-fast-repair.yml" in fast_dispatch_block

print("provider Autopilot in-flight fail-closed guard passed")

# The fleet Autopilot must not treat a generic zero-stream symptom as a
# transferable family defect; keep per-provider causal gating upstream.
assert "ISOLATE_UNVERIFIED=true" in (ROOT / ".github/workflows/provider-brain-autopilot.yml").read_text()

# Every census refresh path must rebuild the execution plan and the Brain
# recovery coverage snapshot in the same commit as the census/batch plan.
census_refresh_workflows = {
    "provider-waf-browser-session.yml": waf,
    "provider-census-sharded.yml": census,
    "provider-retest.yml": retest,
    "targeted-transport-census-projection.yml": (
        ROOT / ".github/workflows/targeted-transport-census-projection.yml"
    ).read_text(encoding="utf-8"),
    "residential-replay-census-projection.yml": (
        ROOT / ".github/workflows/residential-replay-census-projection.yml"
    ).read_text(encoding="utf-8"),
}
for name, workflow in census_refresh_workflows.items():
    plan_pos = workflow.index("scripts/build_provider_execution_plan.py")
    coverage_pos = workflow.index("scripts/build_brain_recovery_coverage.py", plan_pos)
    assert "--allow-uncovered" in workflow[coverage_pos:coverage_pos + 400], name
    after = workflow[coverage_pos:]
    assert "git add" in after, name
    assert "automation/provider-execution-plan-latest.json" in after, name
    assert "automation/provider-brain-recovery-coverage.json" in after, name
print("census refresh execution-plan and Brain coverage sync passed")
