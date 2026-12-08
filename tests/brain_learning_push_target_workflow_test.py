#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
workflow = (ROOT / ".github/workflows/brain-learning-lab.yml").read_text(encoding="utf-8")

required = [
    "REQUESTED_TARGET_PROVIDER",
    "REQUESTED_ARCHITECTURE_FORCE",
    "target_provider:",
    "architecture_force:",
    "automation/provider-census-status.json",
    "automation/provider-repair-learn-handoff-v1.json",
    "target provider is not eligible for current Learning/FORCE scope",
    "environmentQueue",
    "authorityRediscoveryQueue",
    "dynamicVariantProviders",
    "automation/provider-repair-batch-plan-latest.json",
    "targeted Learning cohort escaped",
    "current non-disabled providers under explicit architecture FORCE",
    "explicit-force-completeness-learning",
    "autopilot-targeted-core-learning",
    "target provider is not LEARN/pending in current handoff",
    'provider_filter="$target_provider"',
    "target-scoped-handoff",
    'json.dump(data,open(sys.argv[4],"w",encoding="utf-8"),ensure_ascii=False,indent=2)',
    'echo "target_provider=$target_provider"',
    'echo "architecture_force=$architecture_force"',
    "steps.learning-slot.outputs.target_provider",
    "steps.learning-slot.outputs.architecture_force",
    "required_set=set(required)",
    "cached['rows']=filtered_rows",
    "cached['providerCount']=len({",
    'if [ -n "$TARGET_PROVIDER" ]; then args+=(--provider "$TARGET_PROVIDER"); fi',
    'args+=(--batch-plan /tmp/current-learning-repair-batch-plan.json)',
]
for needle in required:
    assert needle in workflow, needle

parse_index = workflow.index("trigger_target=")
census_index = workflow.index("target provider is not eligible for current Learning/FORCE scope")
handoff_index = workflow.index("target provider is not LEARN/pending in current handoff")
filter_index = workflow.index('provider_filter="$target_provider"')
queue_step = workflow.index("- name: Run adaptive Learning provider queue")
queue_index = workflow.index("steps.learning-slot.outputs.target_provider", queue_step)
assert parse_index < census_index < handoff_index < filter_index < queue_index

# Explicit provider targeting is independent from the ephemeral fastHandoff
# marker. The selector may legitimately return fastHandoff=false after Repair
# has consumed its transient marker, while the provider remains current
# repairQueue + LEARN/pending debt.
target_scope_start = workflow.rfind("repair={", parse_index, census_index)
assert target_scope_start >= 0, workflow[parse_index:census_index]
target_block = workflow[target_scope_start:filter_index]
assert "/tmp/fast-learning-handoff.json" not in target_block, target_block
assert "repairQueue" in target_block, target_block
assert "current" in target_block, target_block
assert "force and target in current" in target_block, target_block
assert "explicit-force-completeness-learning" in target_block, target_block
assert "completenessProviders" in target_block, target_block
assert "force=str(sys.argv[5]" in target_block, target_block

handoff_selector = workflow.index("python scripts/select_fast_learning_handoff.py")
multi_start = workflow.index('if [ -n "$target_providers" ]; then', handoff_selector)
multi_end = workflow.index('elif [ -n "$target_provider" ]; then', multi_start)
multi_block = workflow[multi_start:multi_end]
assert 'environmentQueue' in multi_block, multi_block
assert 'eligible=(repair|environment|authority|dynamic|current) if force else (repair|environment|authority|dynamic)' in multi_block, multi_block
assert 'completeness_targets=' in multi_block, multi_block
assert 'explicit-force-completeness-learning' in multi_block, multi_block
assert 'provider-fast-repair.json' not in multi_block, multi_block
assert 'Routine Learning remains exact current census debt scoped' in multi_block, multi_block
assert 'scope="current non-disabled providers under explicit architecture FORCE" if force else "current repair/environment/authority-rediscovery/dynamic-completeness queues"' in multi_block, multi_block
assert 'autopilot-targeted-core-learning' in multi_block, multi_block
assert 'autopilot-targeted-authority-learning' in multi_block, multi_block
assert 'authorityRediscoveryProviders' in multi_block, multi_block
assert 'autopilot-targeted-completeness-learning' in multi_block, multi_block
assert 'same_run=str(plan.get("sourceRunId") or "")==str(census.get("runId") or "")' in multi_block, multi_block
assert "current-learning-repair-batch-plan.json" in multi_block
assert "sourceTriggerSha" in multi_block
assert "eligible-=disabled" in multi_block
assert "FIELD_LEARNING_COHORT_LIFECYCLE_SUPPRESSED" in multi_block
assert 'target_providers="$provider_filter"' in multi_block
assert "targeted Learning cohort is empty after lifecycle suppression" in multi_block
assert "target-scoped-handoff" in workflow, workflow
assert "explicit-force-completeness-learning" in workflow, workflow
assert 'row.get("owner")' in target_block or "row.get('owner')" in target_block, target_block
assert 'row.get("status")' in target_block or "row.get('status')" in target_block, target_block

lines = workflow.splitlines()
marker = "automation/provider-census-status.json automation/provider-repair-learn-handoff-v1.json /tmp/fast-learning-handoff.json \"$architecture_force\" <<'PY'"
start = next(i for i,line in enumerate(lines) if marker in line)
end = next(i for i in range(start + 1, len(lines)) if lines[i].strip() == "PY")
assert all(lines[i].startswith("          ") for i in range(start + 1, end + 1)), lines[start:end + 1]

print("Brain push-targeted Learning workflow contract passed")

trigger_block = workflow[workflow.index("trigger_target="):workflow.index('target_provider="$(printf', workflow.index("trigger_target="))]
assert "trigger_force=" in trigger_block
assert "trigger_targets=" in trigger_block
assert 'target_providers="$trigger_targets"' in trigger_block
assert "architecture_force=true" in trigger_block
assert "needs.experiment.outputs.architecture_force == 'true'" in workflow
assert "needs.experiment.outputs.architecture_force != 'true'" in workflow
assert 'elif [ "${FAST_HANDOFF:-false}" = "true" ] && [ -n "${FAST_MISSING_PROVIDERS:-}" ]; then' in workflow
assert 'FIELD_BRAIN_LLM_TARGETED_BUDGET' in workflow
assert 'model_timeout=45' in workflow
targeted_budget = workflow[workflow.index('elif [ "${FAST_HANDOFF:-false}" = "true" ] && [ -n "${FAST_MISSING_PROVIDERS:-}" ]; then'):workflow.index("          fi", workflow.index('elif [ "${FAST_HANDOFF:-false}" = "true" ] && [ -n "${FAST_MISSING_PROVIDERS:-}" ]; then'))]
# Source-pinned real targeted Qwen runs need ~225 JSON tokens; previous 160
# first-pass truncated, then 320 retry succeeded. Untargeted budget stays 160.
assert 'model_workers=2' in targeted_budget
assert 'model_timeout=105' in targeted_budget
assert 'max_tokens=320' in targeted_budget
assert 'max_tokens=160' not in targeted_budget
assert 'effective_filter="${FAST_MISSING_PROVIDERS}"' in workflow
assert 'effective_filter="${PROVIDER_FILTER:-}"' in workflow
assert 'if [ "${FAST_HANDOFF:-false}" = "true" ]; then\n            effective_filter="${FAST_MISSING_PROVIDERS:-}"' not in workflow

cache_start = workflow.index("required_set=set(required)")
cache_end = workflow.index("missing=[p for p in required if p not in covered]", cache_start)
cache_block = workflow[cache_start:cache_end]
assert "filtered_rows" in cache_block
assert "providerId" in cache_block
assert "required_set" in cache_block
assert "cached_path.write_text" in cache_block


# Execute the actual multi-cohort Python heredoc without network or providers.
# Substitute only the temporary plan path so the test cannot touch CI /tmp.
import json
import subprocess
import sys
import tempfile
source=multi_block.split("<<'PY'\n",1)[1].split("\n          PY",1)[0]
source="\n".join(line[10:] for line in source.splitlines())
with tempfile.TemporaryDirectory() as directory:
    tmp=Path(directory); plan=tmp/"plan.json"; state=tmp/"census.json"; result=tmp/"handoff.json"
    source=source.replace("/tmp/current-learning-repair-batch-plan.json",str(plan))
    plan.write_text(json.dumps({"sourceRunId":"run","sourceTriggerSha":"sha","dynamicVariantProviders":["healthy","off"]}))
    state.write_text(json.dumps({"runId":"run","triggerSha":"sha","repairQueue":["pending","off"],"environmentQueue":[],"authorityRediscoveryQueue":["authority"],"lifecycleDisabledQueue":["off"],"providers":[{"provider":"pending","status":"NO PROOF"},{"provider":"authority","status":"NO PROOF"},{"provider":"healthy","status":"FULL OK"},{"provider":"off","status":"DISABLED"}]}))
    def run_scope(request,force="false"):
        return subprocess.run([sys.executable,"-c",source,request,str(state),str(result),force],capture_output=True,text=True)
    good=run_scope("pending,authority,off,healthy")
    assert good.returncode==0,(good.stdout,good.stderr)
    payload=json.loads(result.read_text())
    assert payload["providers"]==["pending","authority","healthy"],payload
    assert payload["authorityRediscoveryProviders"]==["authority"],payload
    assert "LIFECYCLE_SUPPRESSED" in good.stdout
    assert run_scope("off").returncode!=0
    assert run_scope("pending,unknown").returncode!=0
    assert run_scope("pending,off","true").returncode!=0
    plan.write_text(json.dumps({"sourceRunId":"run","sourceTriggerSha":"wrong","dynamicVariantProviders":["healthy"]}))
    assert run_scope("healthy").returncode!=0
print("Learning cohort scope executable regression passed")
