#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "generate_release_hashes.py"
spec = importlib.util.spec_from_file_location("release_hashes_under_test", SCRIPT)
assert spec is not None and spec.loader is not None
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

assert "availability-history.json" in module.IGNORED_FILES
assert "availability-report.json" in module.IGNORED_FILES
for mutable_evidence in (
    "PROVIDER_CENSUS_STATUS.md",
    "automation/provider-census-status.json",
    "automation/provider-repair-batch-plan-latest.json",
    "automation/provider-waf-browser-session-latest.json",
    "automation/provider-brain-recovery-coverage.json",
    "automation/PROVIDER-HISTORY-MATRIX.md",
    "automation/provider-history-matrix.json",
    "automation/current-bytes-full-provider-census-latest-summary.json",
    "automation/provider-census-proof-history.json",
    "automation/provider-authority-status.json",
    "automation/provider-repair-difficulty-latest.json",
    "automation/provider-repair-learn-handoff-v1.json",
    "docs/PROVIDER_REPAIR_DIFFICULTY.md",
):
    assert mutable_evidence in module.IGNORED_FILES
assert ".github/ci-status/" in module.IGNORED_PREFIXES
assert ".github/triggers/" in module.IGNORED_PREFIXES
assert ".github/workflows/tmp-" in module.IGNORED_PREFIXES
for evidence_prefix in (
    "automation/current-bytes-full-provider-census-",
    "automation/provider-census-sharded-",
    "automation/provider-waf-browser-session-",
    "automation/provider-repair-batch-plan-",
    "automation/provider-onboarding-pending-",
):
    assert evidence_prefix in module.IGNORED_PREFIXES
assert "automation/platform-runtime-contracts.json" in module.CORE_FILES
assert "automation/nuvio-tv-runtime-contract.json" in module.CORE_FILES
assert "automation/nuvio-client-upstreams.json" in module.CORE_FILES
assert "automation/nuvio-client-compatibility-matrix.json" in module.CORE_FILES
assert "scripts/runtime_contract_gate.py" in module.CORE_FILES
assert "scripts/nuvio_runtime_compatibility.py" in module.CORE_FILES
assert "automation/nuvio-client-safety-findings.json" in module.CORE_FILES
assert "scripts/check_nuvio_client_upstreams.py" in module.CORE_FILES
assert "scripts/sync_release_versions.py" in module.CORE_FILES
assert "scripts/validate_platform_runtime_policy.py" in module.CORE_FILES
assert "scripts/validate_nuvio_tv_runtime_policy.py" in module.CORE_FILES
assert "scripts/apply_provider_overrides.py" in module.CORE_FILES
assert "scripts/reapply_published_overrides.py" in module.CORE_FILES
assert "scripts/provider_materialization_generation.py" in module.CORE_FILES
assert "scripts/materialize_provider_v3_one.py" in module.CORE_FILES
assert "scripts/domain_refresh_transaction_v2.py" in module.CORE_FILES
assert "scripts/reconcile_provider_static_authority.py" in module.CORE_FILES
assert "scripts/reconcile_targeted_provider_publication.py" in module.CORE_FILES
assert "scripts/manage_provider_lifecycle.py" in module.CORE_FILES
assert "scripts/update_provider_v3_domain_config.py" in module.CORE_FILES
assert "scripts/provider_patches/stream_output_sanitizer_v5.py" in module.CORE_FILES
assert "scripts/provider_patches/stream_output_sanitizer_v6.py" in module.CORE_FILES
assert "scripts/provider_patches/runtime_capability_media_safety_v4.py" in module.CORE_FILES
assert "scripts/provider_patches/global_stream_identity_v1.py" in module.CORE_FILES
assert "scripts/provider_patches/global_stream_presentation_v1.py" in module.CORE_FILES
assert "scripts/provider_patches/global_catalogue_alias_recovery_v2.py" in module.CORE_FILES
# Removed historical patch modules must not be reintroduced merely to satisfy
# a stale hash-scope assertion.
for removed in (
    "scripts/provider_patches/vf_catalogue_recovery.py",
    "scripts/provider_patches/nuvio_tv_target_media_v3.py",
    "scripts/provider_patches/nuvio_tv_target_media_v4.py",
    "scripts/provider_patches/expose_strict_wrapper_original.py",
    "scripts/provider_patches/target_media_host_filter_v4.py",
):
    assert removed not in module.CORE_FILES
assert "automation/platform-runtime-matrix.json" in module.OPTIONAL_CORE_FILES
assert "automation/platform-runtime-policy.json" in module.OPTIONAL_CORE_FILES

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / "durable.txt").write_text("release-input\n", encoding="utf-8")
    (root / "availability-history.json").write_text('{"value":1}\n', encoding="utf-8")
    (root / "availability-report.json").write_text('{"value":1}\n', encoding="utf-8")
    (root / "PROVIDER_CENSUS_STATUS.md").write_text("run 1\n", encoding="utf-8")
    (root / "automation").mkdir(parents=True)
    (root / "automation/provider-census-status.json").write_text('{"run":1}\n', encoding="utf-8")
    (root / "automation/provider-repair-batch-plan-latest.json").write_text('{"run":1}\n', encoding="utf-8")
    (root / "automation/provider-waf-browser-session-latest.json").write_text('{"run":1}\n', encoding="utf-8")
    (root / "automation/provider-brain-recovery-coverage.json").write_text('{"run":1}\n', encoding="utf-8")
    (root / ".github/ci-status").mkdir(parents=True)
    (root / ".github/triggers").mkdir(parents=True)
    (root / ".github/workflows").mkdir(parents=True)
    (root / ".github/ci-status/current-runs.json").write_text('{"run":1}\n', encoding="utf-8")
    (root / ".github/triggers/query-current-actions-main").write_text("probe-1\n", encoding="utf-8")
    (root / ".github/workflows/release.yml").write_text("name: durable\n", encoding="utf-8")
    (root / ".github/workflows/tmp-diagnostic.yml").write_text("name: temporary\n", encoding="utf-8")
    module.ROOT = root

    before = module.inventory(include_file_hashes=False)
    assert "durable.txt" in before
    assert "availability-history.json" not in before
    assert "availability-report.json" not in before
    assert "PROVIDER_CENSUS_STATUS.md" not in before
    assert "automation/provider-census-status.json" not in before
    assert "automation/provider-repair-batch-plan-latest.json" not in before
    assert "automation/provider-waf-browser-session-latest.json" not in before
    assert "automation/provider-brain-recovery-coverage.json" not in before
    assert ".github/ci-status/current-runs.json" not in before
    assert ".github/triggers/query-current-actions-main" not in before
    assert ".github/workflows/release.yml" in before
    assert ".github/workflows/tmp-diagnostic.yml" not in before

    (root / "availability-history.json").write_text('{"value":2}\n', encoding="utf-8")
    (root / "availability-report.json").write_text('{"value":2}\n', encoding="utf-8")
    (root / "PROVIDER_CENSUS_STATUS.md").write_text("run 2\n", encoding="utf-8")
    (root / "automation/provider-census-status.json").write_text('{"run":2}\n', encoding="utf-8")
    (root / "automation/provider-repair-batch-plan-latest.json").write_text('{"run":2}\n', encoding="utf-8")
    (root / "automation/provider-waf-browser-session-latest.json").write_text('{"run":2}\n', encoding="utf-8")
    (root / "automation/provider-brain-recovery-coverage.json").write_text('{"run":2}\n', encoding="utf-8")
    (root / ".github/ci-status/current-runs.json").write_text('{"run":2}\n', encoding="utf-8")
    (root / ".github/triggers/query-current-actions-main").write_text("probe-2\n", encoding="utf-8")
    (root / ".github/workflows/tmp-diagnostic.yml").write_text("name: temporary-v2\n", encoding="utf-8")
    assert module.inventory(include_file_hashes=False) == before

    (root / "durable.txt").write_text("changed-release-input\n", encoding="utf-8")
    after = module.inventory(include_file_hashes=False)
    assert after["durable.txt"] != before["durable.txt"]

print("release hash scope tests passed")
