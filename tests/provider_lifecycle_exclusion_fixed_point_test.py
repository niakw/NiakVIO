#!/usr/bin/env python3
"""Real shared-authority fixed-point: Lifecycle and Exclusion cannot oscillate."""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import manage_provider_lifecycle as lifecycle

spec=importlib.util.spec_from_file_location(
    "provider_exclusion_policy_fixed_point",
    ROOT/"scripts/reconcile_excluded_provider_scope.py",
)
assert spec and spec.loader
policy=importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)

assert policy.monotonic_exclusion_updated_at("2026-12-09")=="2026-12-09"
assert policy.monotonic_exclusion_updated_at("2026-12-02")=="2026-12-02"
assert policy.monotonic_exclusion_updated_at("2026-11-30")=="2026-12-02"
assert policy.monotonic_exclusion_updated_at("")=="2026-12-02"
assert policy.monotonic_exclusion_updated_at("not-a-date")=="2026-12-02"
assert policy.monotonic_exclusion_updated_at("2026-13-09")=="2026-12-02"

# Run the actual materialization reconciler on the real active table in a
# private temp dir, not production. Archived history must survive both an
# ordinary active-only pass and a new archived row being removed.
document=json.loads((ROOT/"provider-v3-materialization.json").read_text(encoding="utf-8"))
active_ids={str(row["provider"]) for row in document["providers"]}
assert active_ids and all(len(str(row["sha256"]))==64 for row in document["providers"])
static_count=int(document.get("staticKnowledgeProviderCount") or 0)
assert static_count>=len(active_ids)
with tempfile.TemporaryDirectory(prefix="niakvio-lifecycle-exclusion-fixed-point-") as tmp:
    target=Path(tmp)/"provider-v3-materialization.json"
    seed=json.loads(json.dumps(document))
    archived={"cinematheque-de-bretagne","internet-archive"}
    seed["lifecycleReconciledArchivedProviders"]=sorted(archived)
    # Simulate one newly retired provider while current manifest stays active-only.
    seed["providers"].append({
        "provider":"new-retired-probe",
        "sha256":"f"*64,
    })
    target.write_text(json.dumps(seed,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    original=lifecycle.MATERIALIZATION_PATH
    try:
        lifecycle.MATERIALIZATION_PATH=target
        first=lifecycle.reconcile_materialization_report(
            active_ids,static_provider_count=static_count,apply=True)
        assert first["removed"]==["new-retired-probe"],first
        stable=target.read_bytes()
        out=json.loads(stable)
        assert set(out["lifecycleReconciledArchivedProviders"])==archived|{"new-retired-probe"}
        assert {row["provider"] for row in out["providers"]}==active_ids
        assert out["generation"]==document["generation"]
        second=lifecycle.reconcile_materialization_report(
            active_ids,static_provider_count=static_count,apply=True)
        assert not second["removed"],second
        assert target.read_bytes()==stable,"repeating Lifecycle changed metadata without new archived bytes"
        assert not any(pid in active_ids for pid in out["lifecycleReconciledArchivedProviders"])
    finally:
        lifecycle.MATERIALIZATION_PATH=original

# Confirm the competing policy producer uses cumulative union, and its newer
# timestamp is never overwritten by the historical exclusion date.
policy_source=(ROOT/"scripts/reconcile_excluded_provider_scope.py").read_text()
lifecycle_source=(ROOT/"scripts/manage_provider_lifecycle.py").read_text()
assert 'material.get("lifecycleReconciledArchivedProviders") or []' in policy_source
assert 'monotonic_exclusion_updated_at(lifecycle.get("updatedAt"))' in policy_source
assert "sorted(previous_archived | set(removed))" in lifecycle_source
print("FIELD_PROVIDER_LIFECYCLE_EXCLUSION_FIXED_POINT_OK active_bytes_retained=true "
      "archived_history_monotonic=true timestamp_monotonic=true repeated_apply_identical=true")
