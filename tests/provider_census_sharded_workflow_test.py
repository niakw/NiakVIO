#!/usr/bin/env python3
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
text=(ROOT/".github/workflows/provider-census-sharded.yml").read_text(encoding="utf-8")

required=[
    "workflow_run:",
    "PROVIDER - Bulk Onboarding",
    "PROVIDER - Bulk Activation",
    "source_sha: ${{ steps.pin.outputs.sha }}",
    "should_run: ${{ steps.pin.outputs.should_run }}",
    "ref: ${{ needs.prepare.outputs.source_sha }}",
    "shards_json: ${{ steps.pin.outputs.shards_json }}",
    "shard_count: ${{ steps.pin.outputs.shard_count }}",
    "target_providers: ${{ steps.pin.outputs.target_providers }}",
    "shard: ${{ fromJSON(needs.prepare.outputs.shards_json) }}",
    "NIAKVIO_QUICK_YIELD_WORKERS: '20'",
    "NIAKVIO_QUICK_YIELD_PROVIDER_BUDGET: '90'",
    '--shard-count "${{ needs.prepare.outputs.shard_count }}"',
    '--shard-index "${{ matrix.shard }}"',
    "scripts/merge_provider_census_shards.py",
    "scripts/update_provider_census_proof_history.py",
    "scripts/build_provider_repair_batch_plan.py",
    "pattern: provider-census-shard-*",
    "merge-multiple: true",
    "automation/provider-repair-batch-plan-latest.json",
    "automation/provider-execution-plan-latest.json",
    "automation/provider-brain-recovery-coverage.json",
    "scripts/build_provider_execution_plan.py",
    "scripts/build_brain_recovery_coverage.py",
    "automation/provider-bulk-activation-latest.json",
    "provider:\\ bulk\\ activate\\ *",
    'args+=(--provider "$providers")',
    "ci(census-sharded): persist",
    "preserve_newer_repair_attempt",
    "FIELD_SHARDED_CENSUS_REPAIR_ATTEMPT_MERGE",
    "render_provider_census_status_from_state.py",
    "FIELD_SHARDED_CENSUS_STATUS_RENDER",
    "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
    "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9",
    "actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333",
]
for needle in required:
    assert needle in text, needle

assert "matrix.shard + 1" not in text
assert "permissions:\n  contents: write\n  actions: write" in text
assert "permissions:\n      contents: write" in text
assert '"$count" -gt 120' not in text, "historical Global catalogue size must not suppress causal census refresh"
assert "projection_runtime_visible_provider_count" in text
push_block = text.split("  push:", 1)[1].split("\npermissions:", 1)[0]
assert "'scripts/provider_base_store.py'" not in push_block
assert "'provider_catalog.json'" not in push_block
assert "'.github/workflows/provider-census-sharded.yml'" in push_block
assert "'.github/triggers/provider-census-sharded.json'" in push_block
assert "routing=explicit-or-event" in text
assert 'source_workflow="${{ github.event.workflow_run.name }}"' in text
assert '[ "$source_workflow" = "PROVIDER - Bulk Activation" ]' in text
assert text.count("provider-census-shard-${{ matrix.shard }}") >= 2
print("Provider sharded census workflow contract passed")

assert 'if [ "$target_count" -le 4 ]; then shard_count=1; else shard_count=2; fi' in text
assert 'elif [ "$census_scope" = "all" ]; then' in text
assert "shard_count=8" in text
assert "shard_count=4" in text
assert 'args+=(--provider "$TARGET_PROVIDERS")' in text

# Current-byte census must measure exactly what production serves. It may
# validate publication/materialization authority, but must not rebuild provider
# bytes immediately before probing and then stamp those candidate bytes as if
# they were the already-published source.
materialize_block = text.split("- name: Materialize exact current provider bytes", 1)[1].split(
    "- name: Run deterministic provider shard", 1
)[0]
assert "python scripts/materialize_provider_v3_one.py" not in materialize_block
assert "python scripts/validate_published_provider_config.py" in materialize_block
assert "python scripts/validate_provider_materialization_authority.py" in materialize_block
assert "mode=active-target-exact-published-bytes-no-rematerialization" in materialize_block
assert "mode=active-all-exact-published-bytes-no-rematerialization" in materialize_block
assert "mode=pending-exact-staged-bytes" in materialize_block

# The persistence phase may merge newer Brain activity after the sharded status
# was rendered. Never publish the pre-merge Markdown snapshot over canonical JSON.
assert "cp /tmp/PROVIDER_CENSUS_STATUS.md PROVIDER_CENSUS_STATUS.md" not in text, (
    "stale pre-merge dashboard copy must never overwrite canonical merged state"
)
