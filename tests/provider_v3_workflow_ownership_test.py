#!/usr/bin/env python3
from __future__ import annotations
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
policy=json.loads((ROOT/"automation/provider-v3-architecture.json").read_text(encoding="utf-8"))
health_config=json.loads((ROOT/"health-config.json").read_text(encoding="utf-8"))
sources=json.loads((ROOT/"sources.json").read_text(encoding="utf-8"))
routine=(ROOT/".github/workflows/sync.yml").read_text(encoding="utf-8")
brain=(ROOT/".github/workflows/brain-learning-lab.yml").read_text(encoding="utf-8")
repair=(ROOT/".github/workflows/provider-recognition-repair-v6.yml").read_text(encoding="utf-8")
manual=(ROOT/".github/workflows/provider-v3-reconstruct-all.yml").read_text(encoding="utf-8")
domain=(ROOT/".github/workflows/domain-refresh.yml").read_text(encoding="utf-8")
finalizer=(ROOT/".github/workflows/release-finalize.yml").read_text(encoding="utf-8")
nonreg=(ROOT/".github/workflows/provider-non-regression.yml").read_text(encoding="utf-8")
quick_yield=(ROOT/"scripts/audit_provider_quick_yield.py").read_text(encoding="utf-8")
legacy_core=ROOT/".github/workflows/core-media-finalize-main.yml"

assert not legacy_core.exists(), "legacy duplicate Core finalizer workflow must stay deleted"
assert routine.startswith("name: CORE - Verify & Publish")
assert routine.count("schedule:")==1
assert "47 4 * * 2,5" in routine
assert "MODE=deep" in routine
assert "Deep gate - full structural contracts" in routine
assert "Deep - reproject manifests and integrity inventories" in routine

for mode in ("quick","deep"):
    assert policy["routine"][mode]["repair_allowed"] is False
    assert policy["routine"][mode]["provider_fix_mutation_allowed"] is False
    assert policy["routine"][mode]["provider_reconstruction_allowed"] is False

for forbidden in (
    "run_adaptive_deep_repair.py",
    "run_adaptive_quick_repair.py",
    "promote_candidates.py",
    "promote_refresh_candidates.py",
    "materialize_provider_v3_all.py",
    "verify_provider_v3_reverse_rebuild.py",
    "--apply",
):
    assert forbidden not in routine, f"routine workflow must not mutate/reconstruct providers: {forbidden}"

assert "audit_provider_v3_static.py" in routine
assert "build_published_provider_stage.py" in routine
assert "build_observational_health_report.py" in routine

activation=health_config.get("activation") or {}
selection=sources.get("selection_policy") or {}
for dead in ("publish_every_discovered_provider","include_unconfirmed_providers","disable_all_other_statuses"):
    assert dead not in activation, f"obsolete automatic promotion flag returned: {dead}"
assert int(selection.get("minimum_score_enabled",-1))==int(activation.get("minimum_score_enabled",-2))
assert selection.get("quick_deep_mutation_authority") is False
assert "provider-folder lifecycle" in str(selection.get("enabled_status") or "")
assert "proof-driven" in str(selection.get("activation_authority") or "")
assert "promote_candidates.py" not in routine
assert "promote_refresh_candidates.py" not in routine
retired_activation_writers = (
    "upgrade_moviebox_hub46_runtime_v1.py",
    "promote_candidates.py",
    "promote_refresh_candidates.py",
)
workflow_text = "\n".join(
    path.read_text(encoding="utf-8")
    for path in (ROOT / ".github" / "workflows").glob("*.yml")
)
for retired in retired_activation_writers:
    assert retired not in workflow_text, f"retired activation writer must not be invoked by current workflows: {retired}"
moviebox_migration = (ROOT / "scripts" / "upgrade_moviebox_hub46_runtime_v1.py").read_text(encoding="utf-8")
assert 'manifest_overrides", {})["enabled"] = True' not in moviebox_migration
assert 'manifest_overrides.pop("enabled", None)' in moviebox_migration


# Brain owns evidence/memory/hypothesis intelligence. Canonical Repair remains
# the only execution authority and invokes the Brain only inside its strict
# candidate/retest/non-regression transaction.
for required in ("run_brain_learning_queue.py","build_brain_repair_proposal.py","brain-repair/proposal"):
    assert required in brain, f"Brain lost evidence/proposal ownership: {required}"
assert "--include-disabled" in brain or "including disabled providers" in brain

# Provider recognition/correction has one implementation for Repair, scheduled
# Learn and explicit Force. The workflow chooses a mode, but every mode invokes
# this exact script and therefore the same proof/correction gates.
assert repair.startswith("name: LEARN/FORCE - Provider Recognition Repair V6")
assert repair.count('scripts/run_provider_repair_pipeline_v6.py --mode "$MODE"') == 1
for required in (
    "MODE=learn",
    'mode not in {"repair","force"}',
    'str(data.get("mode") or "repair").strip().casefold()',
    "DISPATCH_MODE:-force",
    "Verify only census symptoms were network re-probed",
    "Persist Repair census state",
    "PROVIDER_CENSUS_STATUS.md",
    "automation/provider-census-status.json",
    "Enforce four-version floor on repair candidate",
    "python scripts/build_provider_history_matrix_v3.py",
    "gate_args=(python scripts/check_provider_non_regression_v1.py --candidate-gate --base-ref HEAD)",
    'gate_args+=(--all)',
    'gate_args+=(--provider-scope "$representative_scope")',
    "scripts/run_provider_brain_repair.py",
    "scripts/build_brain_repair_experience.py",
    "automation/provider-brain-repair-latest.json",
    "automation/brain-repair-experience.json",
):
    assert required in repair, f"canonical provider repair workflow missing: {required}"
pipeline=(ROOT/"scripts/run_provider_repair_pipeline_v6.py").read_text(encoding="utf-8")
for required in (
    "recover_provider_routes_from_upstreams.py",
    "merge_provider_repair_report_v6.py",
    "apply_provider_route_recovery_report.py",
    "materialize_provider_base_v3_store.py",
    "materialize_provider_v3_all.py",
    "run_provider_brain_repair.py",
    "provider-repair-skip.json",
    "audit_provider_repair_yield_v6.py",
    "--require-upstream-positive-preserved",
):
    assert required in pipeline, f"canonical provider repair pipeline missing: {required}"
assert '"publicationAllowed": False' in pipeline
assert '"mainWritesAllowed": False' in pipeline
brain_runner=(ROOT/"scripts/run_provider_brain_repair.py").read_text(encoding="utf-8")
assert "build_brain_repair_experience.py" in brain_runner
assert "brain-repair-experience.json" in brain_runner

# Manual reconstruction is scoped to the exact current provider publication.
# Historical provider-old/ identities remain archival inputs, never current output.
for required in ("materialize_provider_v3_all.py","verify_provider_v3_reverse_rebuild.py"):

    assert required in manual
assert "Refuse direct main mutation" in manual
assert "NUVIO_PROVIDER_V3_CONTEXT: workspace" in manual
assert "Require source migrations to be fixed-point" in manual
assert "FIELD_PROVIDER_SOURCE_MIGRATION_FIXED_POINT changed=false" in manual
assert "git diff --exit-code" in manual
assert manual.index("Require source migrations to be fixed-point") < manual.index("Reconcile exact Global+France structured authority")

# Domain Refresh owns only address authority and its bounded provider-owned
# projection: CONFIG DATA plus explicit old-host -> current-host rewrites inside
# pre-Core PROVIDER.* Lego. It must never execute Repair or rematerialize/mutate
# the global Core.
for required in (
    "domain_refresh_priority_wrapper.py",
    "provider_dns_preflight.mjs",
    "continue-on-error: true",
    "generate_language_manifests.py",
    "sync_release_versions.py",
    "generate_release_hashes.py",
    "validate_release_integrity.py",
    "provider-hubs.json",
):
    assert required in domain, f"domain refresh ownership missing: {required}"
for forbidden in (
    "run_provider_repair_pipeline_v6.py",
    "run_adaptive_deep_repair.py",
    "run_adaptive_quick_repair.py",
    "promote_candidates.py",
    "promote_refresh_candidates.py",
    "materialize_provider_v3_all.py",
    "verify_provider_v3_reverse_rebuild.py",
    "update_provider_v3_domain_config.py",
):
    assert forbidden not in domain, f"Domain Refresh must stay CONFIG/domain-only: {forbidden}"
transaction=(ROOT/"scripts/domain_refresh_transaction_v2.py").read_text(encoding="utf-8")
for required in (
    "replace_provider_fix",
    "project_domain_owned_provider_legos",
    "domain refresh changed bytes beyond CONFIG + authorized provider host projection",
    '"core_mutation": False',
    "projection_active_provider_ids",
    "current_provider_ids",
    "if provider_id not in current_provider_ids:",
    "domain refresh refuses historical/non-current provider selection",
    'materialization["providerCount"] = len(active_ids)',
    'materialization["expectedProviderCount"] = len(active_ids)',
    '"scope_provider_count": len(selected or current_provider_ids)',
):
    assert required in transaction, f"Domain Refresh current-provider scope missing: {required}"
assert "requires 96/96 state" not in transaction
assert "group: niakvio-domain-refresh-main" in domain
assert "cancel-in-progress: false" in domain
assert "group: niakvio-release-finalizer-main" in finalizer
assert "cancel-in-progress: true" in finalizer
assert "cancel-in-progress: false" not in finalizer
assert "FIELD_DOMAIN_RELEASE_HANDOFF" in domain
assert "FIELD_RELEASE_REQUEUED" in finalizer
assert "python3 scripts/reconcile_provider_static_authority.py --apply" in finalizer
assert finalizer.index("python3 scripts/reconcile_provider_static_authority.py --apply") < finalizer.index("python3 scripts/materialize_provider_v3_all.py")
# Release jobs can queue behind read-only evidence; pin executable input at
# event SHA then merge ONLY explicitly approved non-executable drift.
assert "inputs.expected_sha || github.sha" in finalizer
assert 'git diff --name-status "$BASE_SHA" "$CURRENT_SHA"' in finalizer
assert 'domain_refresh_publication_drift_gate.py --drift-file' in finalizer
assert finalizer.index('domain_refresh_publication_drift_gate.py --drift-file') < finalizer.index('git merge --no-ff --no-edit origin/main')
assert 'git merge-base --is-ancestor "$BASE_SHA" "$CURRENT_SHA"' in finalizer
assert 'FIELD_RELEASE_PUBLISH_BLOCKED reason=executable_main_drift' in finalizer
assert 'python3 scripts/validate_release_integrity.py' in finalizer
assert finalizer.index('git merge --no-ff --no-edit origin/main') < finalizer.index('git push origin HEAD:main')
assert "git push --force" not in finalizer
assert "actions: write" in finalizer
assert "post_census:" in finalizer
assert "FIELD_RELEASE_POST_CENSUS_DISPATCH" in finalizer
assert "gh workflow run provider-census-sharded.yml" in finalizer
sanitizer=(ROOT/"scripts/sanitize_provider_hub_registry.py").read_text(encoding="utf-8")
for required in (
    'parser.add_argument("--manifest", default="manifest.json")',
    "manifest_rows = current_provider_rows(Path(args.manifest))",
    "provider_ids = selected or set(manifest_rows)",
    "ensure_registry_coverage(registry, scoped_manifest_rows)",
    "PROVIDER_HUB_REGISTRY_TOTAL_COVERAGE_V1",
    "sanitize(registry, provider_ids)",
    "sanitize_history(history, provider_ids)",
):
    assert required in sanitizer, f"Domain Refresh sanitizer current-manifest scope missing: {required}"

# Non-regression owns the exact four-version ledger plus the rolling accepted
# quick-yield publication floor. Repair is allowed to propose/correct only if its
# non-Learn candidate subsequently satisfies the exact same current provider floor.
# Branch names are deliberately not ownership: workflow_dispatch + PR-to-main are
# permanent entry points, while temporary candidate push branches may change.
assert nonreg.startswith("name: Provider Non-Regression Gate")
for required in (
    "workflow_dispatch:",
    "build_provider_history_matrix_v3.py",
    "check_provider_non_regression_v1.py",
    "audit_provider_quick_yield.py",
    "Materialize exact current provider candidate bytes",
    "Run real rematerialized current-provider candidate census",
    "reconcile_provider_domain_metadata.py --rebuild",
    "materialize_provider_base_v3_store.py",
    "materialize_provider_v3_all.py",
    "validate_published_provider_config.py",
    "provider_js_lego_ownership_test.py",
    "NIAKVIO_QUICK_YIELD_TIMEOUT: '25'",
    "--candidate-gate",
    "provider-v3-quick-yield.json",
    "provider-non-regression-gate.json",
):
    assert required in nonreg, f"non-regression ownership missing: {required}"
assert "pull_request:" in nonreg and "branches: [main]" in nonreg
_nonreg_reconcile = nonreg.index("python scripts/reconcile_provider_domain_metadata.py --rebuild")
_nonreg_base_materialize = nonreg.index("python scripts/materialize_provider_base_v3_store.py", _nonreg_reconcile)
_nonreg_early_reproject = nonreg.index("python scripts/generate_language_manifests.py --manifest manifest.json --report health-report.json", _nonreg_reconcile)
assert _nonreg_early_reproject < _nonreg_base_materialize, (
    "non-regression must reproject domain-reconciled France-only filenames before ProviderBase materialization"
)
_nonreg_materialize = nonreg.index("python scripts/materialize_provider_v3_all.py")
_nonreg_reproject = nonreg.index("python scripts/generate_language_manifests.py --manifest manifest.json --report health-report.json", _nonreg_materialize)
_nonreg_validate = nonreg.index("python scripts/validate_published_provider_config.py", _nonreg_reproject)
assert _nonreg_materialize < _nonreg_reproject < _nonreg_validate, (
    "non-regression must restore Global/VF/no-anime projection parity before validation"
)
# audit_provider_quick_yield has no historical/all switch by design: its complete
# census is the exact current manifest. Lock that structural ownership instead of
# requiring a dead CLI flag that the census never accepted.
for required in (
    'MANIFEST = ROOT / "manifest.json"',
    'current_rows = [',
    'for row in (manifest.get("scrapers") or [])',
    'for row in france_only_catalog_rows(root=ROOT):',
    'for row in current_rows:',
    '"provider_count": provider_count',
):
    assert required in quick_yield, f"quick-yield census must remain current-runtime-authority scoped: {required}"
import re
assert re.search(r"(?<![A-Za-z0-9_-])--all(?![A-Za-z0-9_-])", quick_yield) is None, "quick-yield census must not grow a historical-provider switch"

print("provider v3 workflow ownership contract passed: CORE verify-only + Brain evidence + one Repair engine + current-provider-scoped atomic Domain Refresh publication + current-provider four-version non-regression gate")
