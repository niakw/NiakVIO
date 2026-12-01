#!/usr/bin/env python3
"""Differential publication-safety contract for lifecycle concurrent commits."""
import importlib.util
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "lifecycle_guard", ROOT / "scripts/lifecycle_concurrent_rebase_guard.py"
)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
neutral = [
    "PROVIDER_CENSUS_STATUS.md", "MEMORY.md",
    "automation/provider-census-status.json",
    "automation/provider-waf-browser-session-latest.json",
    "automation/provider-repair-difficulty-latest.json",
    "engine_v2/scripts/learning-lab.mjs",
    "scripts/run_brain_learning_queue.py",
    ".github/workflows/provider-fast-repair.yml",
    "tests/brain_learning_queue_experiment_ledger_test.py",
]
assert mod.safe_remote_changes(neutral)
assert mod.safe_remote_changes([])
for sensitive in (
    "manifest.json", "vf/manifest.json",
    "no-anime/manifest.json", "vf-no-anime/manifest.json",
    "provider-overrides.json", "PROVENANCE.json",
    "provider_catalog.json", "provider-hubs.json",
    "provider-v3-materialization.json",
    "automation/provider-authority-status.json",
    "automation/provider-v3-static-knowledge.json",
    "providers/fsharetv--nuvio--hash.js",
    "provider-disabled/fsharetv--nuvio--hash.js",
    "provider-bases/fsharetv--base--hash.js",
    "provider-old/fsharetv-old.js",
    "scripts/reapply_published_overrides.py",
    "scripts/provider_patches/adaptive_runtime_recovery_v5.py",
    "scripts/provider_base_store.py",
    "scripts/lifecycle_concurrent_rebase_guard.py",
    ".github/workflows/provider-disabled-lifecycle.yml",
    "engine_v2/src/repair-brain.mjs",
    "scripts/unknown-publication-code.py",
    "../provider-overrides.json",
):
    assert not mod.is_safe(sensitive), sensitive
    assert not mod.safe_remote_changes([*neutral, sensitive]), sensitive
print("Lifecycle remote guard passed: source-owned publication changes fail closed")
