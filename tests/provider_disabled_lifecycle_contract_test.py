#!/usr/bin/env python3
from __future__ import annotations
import json
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from manage_provider_lifecycle import (
    RETENTION_DAYS,
    provider_artifacts,
    hold_archival_for_unverified_auto_off,
    immediate_archive_for_unusable_credentials,
)
from current_provider_scope import pending_provider_ids

manifest=json.loads((ROOT/"manifest.json").read_text(encoding="utf-8"))
vf_manifest=json.loads((ROOT/"vf/manifest.json").read_text(encoding="utf-8"))
state=json.loads((ROOT/"automation/provider-disabled-lifecycle.json").read_text(encoding="utf-8"))
root_rows=[row for row in manifest.get("scrapers") or [] if isinstance(row,dict)]
vf_rows=[row for row in vf_manifest.get("scrapers") or [] if isinstance(row,dict)]
root_ids={str(row.get("id") or "").strip().casefold().replace("_","-") for row in root_rows}
vf_only_rows=[
    row for row in vf_rows
    if str(row.get("id") or "").strip().casefold().replace("_","-") not in root_ids
]
visible_rows=[*root_rows,*vf_only_rows]
all_disabled={
    str(row.get("id") or "").strip().casefold().replace("_","-"):row
    for row in visible_rows if row.get("enabled") is False
}
pending=pending_provider_ids() & set(all_disabled)
disabled={pid:row for pid,row in all_disabled.items() if pid not in pending}
active={
    str(row.get("id") or "").strip().casefold().replace("_","-"):row
    for row in visible_rows if row.get("enabled") is not False
}
ledger=state.get("disabled") or {}
# A time threshold cannot erase bytes disabled solely after an exact-byte
# freshness miss; explicit/manual or separately proven terminal lifecycle
# reasons still follow the ordinary seven-day archival contract.
assert hold_archival_for_unverified_auto_off("auto_off_current_architecture_nonfunctional")
assert hold_archival_for_unverified_auto_off("auto_off_current_architecture_regression")
for terminal_reason in ("manual_off_test", "auto_off_upstream_shutdown", "auto_off_domain_authority_exhausted", "disabled"):
    assert not hold_archival_for_unverified_auto_off(terminal_reason), terminal_reason
# Login or secret requirements are terminal for normal usage: archive at once.
for credential_reason in ("disabled_requires_operator_credentials", "disabled_requires_login"):
    assert immediate_archive_for_unusable_credentials(credential_reason), credential_reason
for usable_reason in ("manual_off_test", "auto_off_upstream_shutdown", "disabled"):
    assert not immediate_archive_for_unusable_credentials(usable_reason), usable_reason
hdfull_state = state.get("archived", {}).get("hdfull") or {}
assert hdfull_state.get("reason") == "disabled_requires_operator_credentials", hdfull_state
assert hdfull_state.get("state") == "archived-provider-old", hdfull_state
assert "hdfull" not in root_ids and "hdfull" not in pending, "HDFull must stay absent from current manifests"
assert not (ROOT / "provider-disabled/hdfull--nuvio--3a76641949ba4d9b.js").exists()
assert (ROOT / "provider-old/providers/hdfull--nuvio--3a76641949ba4d9b.js").is_file()

assert state.get("retentionDays") == RETENTION_DAYS
assert set(disabled)==set(ledger), (set(disabled),set(ledger))
assert not (set(active)&set(all_disabled))
assert pending.isdisjoint(ledger)

for row in root_rows:
    pid=str(row.get("id") or "").strip().casefold().replace("_","-")
    if row.get("enabled") is False:
        assert str(row.get("filename") or "").startswith("provider-disabled/"), (pid,row.get("filename"))
    else:
        assert str(row.get("filename") or "").startswith("providers/"), (pid,row.get("filename"))
    assert (ROOT/str(row["filename"])).is_file(), pid

for row in vf_only_rows:
    pid=str(row.get("id") or "").strip().casefold().replace("_","-")
    filename=str(row.get("filename") or "")
    expected_prefix="../provider-disabled/" if row.get("enabled") is False else "../providers/"
    assert filename.startswith(expected_prefix), (pid,filename)
    assert ((ROOT/"vf")/filename).resolve().is_file(), pid

for pid in pending:
    row=all_disabled[pid]
    assert not row.get("disabledAt") and not row.get("purgeAfter"), (pid,row)

for pid,row in disabled.items():
    disabled_at=date.fromisoformat(str(row.get("disabledAt")))
    purge_after=date.fromisoformat(str(row.get("purgeAfter")))
    assert purge_after-disabled_at == timedelta(days=RETENTION_DAYS), (pid,disabled_at,purge_after)
    assert ledger[pid].get("state")=="disabled-retained"
    assert ledger[pid].get("manifestVisible") is True

workflow=(ROOT/".github/workflows/provider-disabled-lifecycle.yml").read_text(encoding="utf-8")
assert "- 'automation/provider-census-status.json'" in workflow, "fresh canonical census must trigger lifecycle"
assert "python scripts/reconcile_provider_static_authority.py --apply" in workflow, "lifecycle must self-heal exact managed static authority before projection"
audit_source=(ROOT/"scripts/audit_provider_v3_static.py").read_text(encoding="utf-8")
assert '"current-published-config-recovery"' in audit_source
assert '"activation-static-config"' in audit_source, "proof-bound activation CONFIG must remain exact audit authority"
assert '"managed-config-lego"' in audit_source
reconcile_pos=workflow.index("python scripts/reconcile_provider_static_authority.py --apply")
reactivate_pos=workflow.index("python scripts/reactivate_disabled_from_current_census.py --apply")
first_manage=workflow.index("python scripts/manage_provider_lifecycle.py --apply", reactivate_pos)
classify_pos=workflow.index("python scripts/classify_provider_authority.py --apply-safe-disables", first_manage)
second_manage=workflow.index("python scripts/manage_provider_lifecycle.py --apply", classify_pos)
assert reconcile_pos < reactivate_pos < first_manage < classify_pos < second_manage, (
    "fresh exact-byte reactivation must relocate proven bytes before production "
    "freshness classification, then settle independent safe-disables"
)
# A lifecycle transaction must never commit a provider-local policy SHA
# change without regenerating the actual provider JS/manifest/provenance.
# A cached input hash is not proof; a rebuild must execute under the exact
# published ProviderBase and the final check must still fail closed.
rebuild_check=workflow.index("if ! python scripts/reapply_published_overrides.py --check; then")
rebuild=workflow.index("python scripts/reapply_published_overrides.py\n",rebuild_check)
reproject=workflow.index("python scripts/manage_provider_lifecycle.py --apply",rebuild)
final_fixed_point=workflow.index("python scripts/reapply_published_overrides.py --check",reproject)
assert second_manage < rebuild_check < rebuild < reproject < final_fixed_point
# Lifecycle is the producer of these published bytes, not a passive consumer
# of release-finalizer output. The minimizer, all 4 manifest projections and
# the exact active-union ledger must converge before its commit/push boundary.
global_min=workflow.index("python scripts/finalize_provider_v3_minimizer.py",final_fixed_point)
global_min_check=workflow.index("python scripts/finalize_provider_v3_minimizer.py --check",global_min)
vf_min=workflow.index("python scripts/finalize_france_only_provider_v3_minimizer.py",global_min_check)
vf_min_check=workflow.index("python scripts/finalize_france_only_provider_v3_minimizer.py --check",vf_min)
projection=workflow.index("python scripts/sync_manifest_projection_rows.py",vf_min_check)
projection_check=workflow.index("python scripts/sync_manifest_projection_rows.py --check",projection)
union_reconcile=workflow.index("python scripts/reconcile_active_provider_publication.py",projection_check)
union_validate=workflow.index("python scripts/validate_provider_materialization_authority.py",union_reconcile)
published_fixed=workflow.index("python tests/provider_v3_minimizer_published_test.py",union_validate)
reapply_verified=workflow.index("python scripts/reapply_published_overrides.py --check",published_fixed)
commit_boundary=workflow.index("- name: Commit lifecycle transition if needed",reapply_verified)
assert final_fixed_point < global_min < global_min_check < vf_min < vf_min_check < projection < projection_check < union_reconcile < union_validate < published_fixed < reapply_verified < commit_boundary
assert "node-version: '24'" in workflow
assert "npm ci --ignore-scripts --no-audit --no-fund" in workflow
assert "provider-policy-changed:" in workflow
assert "python scripts/build_provider_disabled_recovery_queue.py" in workflow, "lifecycle must preserve eligible auto-disabled Brain recovery debt"
assert "provider_disabled_current_census_reactivation_test.py" in workflow
assert "current_bytes_census_lifecycle_handoff_test.py" in workflow
assert "automation/provider-disabled-reactivation-ledger.json" in workflow
assert "automation/provider-disabled-current-census-reactivation-latest.json" in workflow
# Retained disabled providers stay in static Brain knowledge, not in executable
# materialization authority. This keeps lifecycle aligned with the canonical
# Global+France active byte ledger.
lifecycle_source=(ROOT/"scripts/manage_provider_lifecycle.py").read_text(encoding="utf-8")
assert "day >= purge_day or immediate_archive_for_unusable_credentials(reason)" in lifecycle_source
assert '"disabled_requires_operator_credentials"' in lifecycle_source
assert '"archiveHoldReason": "independent_negative_proof_pending"' in lifecycle_source
assert "active providers missing from materialization ledger" in lifecycle_source
assert "reconcile_materialization_from_active_bundles(apply=True)" in lifecycle_source
assert "reconcile_provider_base_store_metadata(" in lifecycle_source
assert "base_store.provider_base_store_metadata(" in lifecycle_source
assert "store.update(metadata)" in lifecycle_source
assert "reconcile_verified_common_provider_base(" in lifecycle_source
assert "base_store.build_clean_provider_seed" in lifecycle_source
assert "base_store.write_base" in lifecycle_source
assert "published_provider_unchanged=true" in lifecycle_source

# Exercise the generic state transition against synthetic generated bytes, not
# a provider-specific exception. A dry-run must be read-only, and repeat must
# converge without overwriting retained history.
import hashlib
from unittest.mock import patch
from manage_provider_lifecycle import reconcile_verified_common_provider_base
import provider_base_store
with tempfile.TemporaryDirectory(prefix="niakvio-common-base-") as folder:
    root=Path(folder)
    old_file=root/"old.js"
    new_file=root/"new.js"
    old_file.write_bytes(b"/* old clean common base */")
    canonical=b"/* latest clean common base */"
    old_digest=hashlib.sha256(old_file.read_bytes()).hexdigest()
    digest=hashlib.sha256(canonical).hexdigest()
    row={"base_filename":"provider-bases/demo--base--old.js",
         "base_sha256":old_digest,
         "base_source":provider_base_store.CLEAN_RECONSTRUCTION_SOURCE,
         "clean_reconstruction_verified":True,
         "clean_reconstruction_required":False,
         "clean_reconstruction_authoring_version":provider_base_store.CLEAN_RECONSTRUCTION_AUTHORING_VERSION}
    original_row=dict(row)
    def fake_resolve(pid, current, require=True):
        assert pid=="demo"
        path=new_file if current["base_sha256"]==digest else old_file
        return path, current["base_sha256"]
    def fake_write(pid, value):
        assert pid=="demo" and value==canonical
        new_file.write_bytes(value)
        return "provider-bases/demo--base--"+digest[:16]+".js", digest
    with patch.object(provider_base_store, "resolve_base", side_effect=fake_resolve), \
         patch.object(provider_base_store, "write_base", side_effect=fake_write):
        assert reconcile_verified_common_provider_base("demo",row,canonical,apply=False)
        assert row==original_row and old_file.is_file() and not new_file.exists()
        assert reconcile_verified_common_provider_base("demo",row,canonical,apply=True)
        assert row["base_sha256"]==digest and new_file.read_bytes()==canonical
        assert old_file.read_bytes()==b"/* old clean common base */"
        assert not reconcile_verified_common_provider_base("demo",row,canonical,apply=True)
        not_verified=dict(row,clean_reconstruction_verified=False)
        assert not reconcile_verified_common_provider_base("demo",not_verified,b"mismatched",apply=True)
        assert not_verified["base_sha256"]==digest
assert 'provenance["provider_base_store"] = metadata' not in lifecycle_source
assert "PROVENANCE.json" in workflow
assert "visible providers missing from materialization ledger" not in lifecycle_source
assert "materialization_ids == active_union" in workflow
assert "materialization_ids == runtime_visible_ids" not in workflow
assert "staticKnowledgeProviderCount" in workflow
assert "rebuild_active_union_manifest" not in lifecycle_source
assert "ACTIVE_UNION_MANIFEST" not in lifecycle_source
assert "native-hub46/manifest.json" not in lifecycle_source
assert "manifest-hub46.json" not in lifecycle_source


with tempfile.TemporaryDirectory(prefix="provider-lifecycle-prefix-") as tmp:
    folder=Path(tmp)
    exact=folder/"voiranime--nuvio--0123456789abcdef.js"
    child=folder/"voiranime-homes--nuvio--fedcba9876543210.js"
    workspace=folder/"voiranime-0011223344556677.js"
    for path in (exact,child,workspace):
        path.write_text("// fixture\n",encoding="utf-8")
    matched=[path.name for path in provider_artifacts(folder,"voiranime")]
    assert matched==sorted([exact.name,workspace.name]), matched
    assert child.name not in matched, matched

print(
    f"provider disabled lifecycle contract passed active={len(active)} "
    f"disabled={len(disabled)} pending={len(pending)} retention={RETENTION_DAYS} vf_only={len(vf_only_rows)}"
)

# A lifecycle mutation changes executable/manifests and must hand the exact
# transition SHA to release finalization. A no-op lifecycle must not dispatch.
assert "actions: write" in workflow
commit_block=workflow.split("- name: Commit lifecycle transition if needed",1)[1]
assert 'GH_TOKEN: ${{ github.token }}' in commit_block
assert 'transition_sha="$(git rev-parse HEAD)"' in commit_block
assert 'git push origin HEAD:${{ github.ref_name }}' in commit_block
assert "gh workflow run release-finalize.yml" in commit_block
assert '-f expected_sha="$transition_sha"' in commit_block
assert '-f post_census=true' in commit_block
assert 'id: commit' in workflow
assert 'echo "changed=false" >> "$GITHUB_OUTPUT"' in commit_block
assert 'FIELD_PROVIDER_LIFECYCLE_AUTOPILOT stable_catalogue=true' in workflow
assert 'gh workflow run provider-brain-autopilot.yml' in workflow
assert "FIELD_PROVIDER_LIFECYCLE_RELEASE_FINALIZE_DISPATCH sha=$transition_sha" in commit_block
assert 'transition_base="$(git rev-parse HEAD^)"' in commit_block
assert 'git fetch --quiet origin "${{ github.ref_name }}"' in commit_block
assert "FIELD_PROVIDER_LIFECYCLE_SUPERSEDED" in commit_block
assert "scripts/lifecycle_concurrent_rebase_guard.py" in commit_block
assert 'git -c rerere.enabled=false rebase --onto "$remote_sha" "$transition_base"' in commit_block
assert 'if git push origin HEAD:' in commit_block
assert 'for attempt in 1 2 3 4 5; do' in commit_block
assert 'git diff --check HEAD^ HEAD' in commit_block
assert 'python tests/provider_lifecycle_remote_rebase_gate_test.py' in workflow
assert 'git push --force' not in commit_block and '--force-with-lease' not in commit_block

assert "gh workflow run provider-disabled-lifecycle.yml" in commit_block
no_change=commit_block.index("PROVIDER_LIFECYCLE_NO_CHANGE")
retry=commit_block.index("gh workflow run provider-disabled-lifecycle.yml")
dispatch=commit_block.index("gh workflow run release-finalize.yml")
assert no_change < retry < dispatch
print("provider lifecycle exact release-finalization and stale-run replay contract passed")
