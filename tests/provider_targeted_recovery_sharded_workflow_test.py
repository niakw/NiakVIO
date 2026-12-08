#!/usr/bin/env python3
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
mono=(ROOT/".github/workflows/temp-targeted-regression-recovery.yml").read_text(encoding="utf-8")
sharded=(ROOT/".github/workflows/provider-targeted-recovery-sharded.yml").read_text(encoding="utf-8")

for needle in [
    'meaningful_scope=bool(targets) or str(scope.get("mode") or "") in {"providers","all"}',
    "should_run={'true' if count<=120 and not bulk_push and meaningful_scope else 'false'}",
    "FIELD_TARGETED_RECOVERY_ROUTE",
    'message.startswith("provider: bulk stage ")',
    'message.startswith("provider: bulk activate ")',
    "needs.size.outputs.should_run == 'true'",
    "scripts/run_provider_targeted_recovery.py",
    "--shard-count 1",
    "--max-workers 20",
    "target_providers: ${{ steps.route.outputs.target_providers }}",
    "scripts/select_provider_materialization_scope.py",
    "TARGET_PROVIDERS: ${{ needs.size.outputs.target_providers }}",
    'scripts/materialize_provider_v3_one.py "$provider" --preserve-structured-data',
    "FIELD_TARGETED_RECOVERY_MATERIALIZATION mode=providers",
    'args+=(--provider "$provider")',
    "FIELD_TARGETED_RECOVERY_STALE_NOT_PERSISTED",
    "FIELD_TARGETED_RECOVERY_NEUTRAL_DRIFT_REBASE",
    'git merge-base --is-ancestor "$source_sha" "$remote_main"',
    '.github/triggers/provider-fast-repair.json|MEMORY.md) ;;',
    'source_census="$(python -c',
    'remote_census="$(git show "$remote_main:automation/provider-census-status.json"',
    '".github/triggers/provider-targeted-recovery.json"',
    'probe_trigger_path=".github/triggers/provider-targeted-recovery.json"',
    'repair_trigger_path=".github/triggers/provider-recognition-repair-v6.json"',
    "if probe_trigger_path in changed:",
    'trigger.get("targetProviders")',
    'scope.get("mode")=="none"',
]:
    assert needle in mono, needle

for needle in [
    "Provider Targeted Recovery - Sharded",
    "provider_count>120",
    "matrix:",
    "shard: [0, 1, 2, 3, 4, 5, 6, 7]",
    "--shard-count 8",
    '--shard-index "${{ matrix.shard }}"',
    "scripts/merge_provider_targeted_recovery_shards.py",
    "scripts/refine_provider_repair_batches.py",
    "provider-targeted-recovery-shard-*",
    "ci(repair-sharded): persist targeted recovery",
    "provider-brain-autopilot.yml",
    "FIELD_PROVIDER_SHARDED_AUTOPILOT",
    "actions: write",
]:
    assert needle in sharded, needle

assert "projection_runtime_visible_provider_count" in mono
assert 'open("manifest.json",encoding="utf-8")' not in mono
assert "projection_runtime_visible_provider_count" in sharded
assert 'manifest=json.loads(Path("manifest.json")' not in sharded
assert "count<=120" in mono
assert "provider_count>120" in sharded
assert "scripts/nuvio_tv_probe_tmdb_ci.cjs" in mono
assert "scripts/nuvio_tv_probe_tmdb_ci.cjs" in sharded
# Same causal failure family: global materialization changes filenames shared
# with VF, so all eight independent shards must reproject before validating
# the Global+France union, as release-finalize and monolithic recovery do.
start = sharded.index("python scripts/materialize_provider_v3_all.py")
sync = sharded.index("python scripts/sync_manifest_projection_rows.py", start)
parity = sharded.index("python scripts/sync_manifest_projection_rows.py --check", sync)
strict = sharded.index("python scripts/validate_published_provider_config.py", parity)
assert start < sync < parity < strict

# Source-pinned run 47967506876 rebuilt 72 bundles but validated the union
# before copying new Global hash filenames into shared VF entries, causing
# videasy mismatch. The same canonical parity contract as release-finalize
# must execute only AFTER global rematerialization and BEFORE validation.
full_branch=mono.index("python scripts/materialize_provider_v3_all.py")
sync_branch=mono.index("python scripts/sync_manifest_projection_rows.py",full_branch)
check_branch=mono.index("python scripts/sync_manifest_projection_rows.py --check",sync_branch)
validate_branch=mono.index("python scripts/validate_published_provider_config.py",check_branch)
assert full_branch < sync_branch < check_branch < validate_branch
assert "python scripts/reconcile_targeted_provider_publication.py" in mono
assert "python scripts/sync_manifest_projection_rows.py --check" in mono
assert "ThreadPoolExecutor" not in mono
assert "tmp/provider-max-repair-proof-20260919" not in mono
assert "Persist structured Provider CONFIG drifts on repair branch" not in mono
print("Provider targeted recovery workflow size routing passed")
