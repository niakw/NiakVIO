#!/usr/bin/env python3
"""Guard the current ownership split between verification and release publication.

sync.yml validates published bytes and only publishes observation reports.
release-finalize.yml owns the atomic provider/runtime publication transaction.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sync = (ROOT / ".github" / "workflows" / "sync.yml").read_text(encoding="utf-8")
finalizer = (ROOT / ".github" / "workflows" / "release-finalize.yml").read_text(encoding="utf-8")

# Verification workflow: never mutates runtime/provider inputs.
assert sync.startswith("name: CORE - Verify & Publish")
assert sync.count("schedule:") == 1
assert "47 4 * * 2,5" in sync
assert "python scripts/reapply_published_overrides.py --check" in sync
assert "python scripts/reapply_published_overrides.py\n" not in sync
for forbidden in (
    "--apply",
    "promote_candidates.py",
    "run_adaptive_quick_repair.py",
    "run_adaptive_deep_repair.py",
    "materialize_provider_v3_all.py",
    "git push --force",
):
    assert forbidden not in sync, f"verify workflow must not mutate runtime state: {forbidden}"

quick = sync.index("- name: Quick gate - exact published bytes and critical Core contracts")
deep = sync.index("- name: Deep gate - full structural contracts")
stage = sync.index("- name: Deep - build exact published-provider observation stage")
observe = sync.index("- name: Deep - observe all exact published providers")
reproject = sync.index("- name: Deep - reproject manifests and integrity inventories")
publish = sync.index("- name: Deep - publish reports, manifests and hashes")
assert quick < deep < stage < observe < reproject < publish
assert "python scripts/build_published_provider_stage.py --stage staging-published" in sync
assert "node scripts/health_check.mjs --deep" in sync
assert "python scripts/build_observational_health_report.py" in sync
assert "python scripts/generate_diagnostics.py" in sync
assert "python scripts/generate_release_hashes.py" in sync
assert "python scripts/validate_release_integrity.py" in sync
assert "git diff --exit-code -- providers provider-bases provider-overrides.json provider_catalog.json provider-type-policy.json scripts/provider_patches" in sync

# Deep report publication is allowlisted and uses a freshness guard.
publish_block = sync[publish:]
assert "github.event_name != 'pull_request' && github.ref == 'refs/heads/main'" in publish_block
assert "Deep staged a forbidden runtime/DATA path." in publish_block
assert "FIELD_CORE_PUBLICATION_SKIPPED reason=main_advanced" in publish_block
assert sync.count("push origin HEAD:main") == 1

for critical_path in (
    "provider-overrides.json",
    "provider-type-policy.json",
    "scripts/provider_base_store.py",
    "scripts/provider_patches/**",
    "tests/**",
):
    assert sync.count(f"- '{critical_path}'") >= 2, (
        f"sync push/PR triggers must include {critical_path}"
    )

# Final release workflow: exactly one atomic push after every publication gate.
assert finalizer.startswith("name: CORE - Finalize Accepted Release")
assert finalizer.count("git push origin HEAD:main") == 1
assert "git push --force" not in finalizer
assert "FIELD_RELEASE_PUBLISH_BLOCKED reason=executable_main_drift" in finalizer
assert "FIELD_RELEASE_REQUEUED" in finalizer
assert "domain_refresh_publication_drift_gate.py --drift-file" in finalizer
assert "git merge-base --is-ancestor" in finalizer
assert "git merge --no-ff --no-edit origin/main" in finalizer
assert finalizer.count("python3 scripts/reapply_published_overrides.py --check") >= 1
first_reapply = finalizer.index("python3 scripts/reapply_published_overrides.py")
materialize = finalizer.index("python3 scripts/materialize_provider_v3_all.py", first_reapply)
reapply_check = finalizer.index("python3 scripts/reapply_published_overrides.py --check", materialize)
assert first_reapply < materialize < reapply_check

publish_block = finalizer[finalizer.index("Publish accepted release atomically"):]
assert publish_block.index("domain_refresh_publication_drift_gate.py --drift-file") < publish_block.index(
    "git merge --no-ff --no-edit origin/main"
) < publish_block.index("git push origin HEAD:main")
assert publish_block.rindex("validate_release_integrity.py") < publish_block.index("git push origin HEAD:main")

print("verification/report publication and atomic release finalization workflow test passed")
