#!/usr/bin/env python3
"""Lock Repair sweep planning to the current active Global+France projection union."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import provider_parallel_sweep_plan_v1 as planner  # noqa: E402
from current_provider_scope import active_provider_ids, projection_active_provider_ids  # noqa: E402

planned = planner.catalogue()
planned_set = set(planned)
projection = projection_active_provider_ids()
global_only = active_provider_ids()
france_only = projection - global_only

assert planned, "parallel sweep planner produced an empty executable scope"
assert len(planned) == len(planned_set), "parallel sweep planner duplicated provider identities"
assert planned_set == projection, (
    f"parallel sweep scope drift missing={sorted(projection-planned_set)} "
    f"extra={sorted(planned_set-projection)}"
)
assert france_only, "fixture requires at least one active France-only provider"
assert france_only <= planned_set, (
    "France-only active providers disappeared from Repair sweep planning: "
    + ",".join(sorted(france_only))
)

# Historical regression guards may outlive activation. They must not block the
# active-only parallel sweep, while explicit unknown operator requests remain
# fail-closed in the planner.
plan = planner.plan(24, 4)
trigger = planner.load(planner.TRIGGER) if planner.TRIGGER.exists() else {}
requested_guards = {
    planner.cid(value)
    for value in trigger.get("regressionGuardProviders") or []
    if planner.cid(value)
}
expected_stale = requested_guards - planned_set
assert set(plan["staleRegressionGuardProviders"]) == expected_stale, plan
assert not (set(plan["selectedProviders"]) & expected_stale), plan
assert "unknown explicit providers:" in (ROOT / "scripts/provider_parallel_sweep_plan_v1.py").read_text(encoding="utf-8")
assert "unknown explicit/guard providers:" not in (ROOT / "scripts/provider_parallel_sweep_plan_v1.py").read_text(encoding="utf-8")

workflow = (ROOT / ".github" / "workflows" / "provider-repair-parallel-sweep.yml").read_text(encoding="utf-8")
assert "projection_active_provider_rows" in workflow
assert "projection_active_provider_ids" in workflow
assert 'Path("manifest.json").read_text' not in workflow, "parallel Repair sweep must not regress to Global-only scope"
assert "parallel sweep projection drift" in workflow

# The actual six-way proof workflow must not upload versioned OLD
# acceptance reports when this exact source/target wave times out. In
# #49887082630 wave-03 the runner timed out on 4 target providers before
# the yield stage, yet uploaded a checked-out PlayIMDB 3-provider snapshot.
# This breaks source SHA/provider evidence and creates fake portfolio wins.
batch = (ROOT / ".github/workflows/provider-repair-fast-targeted.yml").read_text(encoding="utf-8")
reset = batch.index("Discard checkout-carried reports before running this batch")
run = batch.index("Run guarded provider batch acceptance")
scoped = batch.index("Verify the exact live batch scope before retaining proof")
upload = batch.index("Upload batch proof")
assert reset < run < scoped < upload
for path in (
    "automation/provider-repair-fast-targeted.json",
    "automation/provider-repair-fast-merged.json",
    "automation/provider-repair-fast-yield.json",
    "automation/provider-repair-fast-summary.json",
):
    assert path in batch[reset:run], "stale generated report not cleaned: " + path
assert "actual==expected" in batch[scoped:upload]
assert 'report.get("targetedProviderCount")==len(expected)' in batch[scoped:upload]
assert 'steps.scoped.outputs.fresh == \'true\'' in batch
assert 'steps.scoped.outputs.fresh != \'true\'' in batch
assert "Create non-authoritative failure receipt if no current proof" in batch
assert "currentExecutedProofAvailable\":False" in batch
assert "providerRepairCertified\":False" in batch
assert "publicationAuthority\":False" in batch
shared_end = batch.index("  prove-wave:")
for contract in ("provider_route_proof_lkg_test.py", "provider_repair_learn_handoff_v1_test.py", "provider_source_pinned_upstream_replay_test.py", "provider_yield_identity_diagnostics_v21_test.py",):
    invocation = "python tests/" + contract
    assert batch.count(invocation) == 1, contract
    assert invocation in batch[:shared_end], contract
assert "if: github.event_name == 'workflow_dispatch'" in batch[shared_end:reset]
# An exact current-census trigger may run ONE family from a live push, but
# ordinary code pushes remain offline and raw signed media stays unuploaded.
assert "needs.plan.outputs.one_off == 'true'" in batch[shared_end:reset]
assert "git','diff-tree','--no-commit-id','--name-only'" in batch[:shared_end]
assert "fetch-depth: 2" in batch[:shared_end], "shallow checkout would hide changed trigger"
assert "terminal-family-current-census-closed-loop" in batch[:shared_end]
assert "--mode trigger --limit 3 --batch-size 3" in batch[:shared_end]
assert "FIELD_BRAIN_CURRENT_TERMINAL_FAMILY_VERDICT" in batch
assert "github.event_name == 'workflow_dispatch' }}" in batch[upload:]
assert "automation/brain-current-terminal-family-safe.json" in batch
assert "needs: [plan, prove-wave]" in batch
assert "group: niakvio-audit-44-source-frontier-${{ github.event_name }}" in batch
assert "cancel-in-progress: ${{ github.event_name != 'workflow_dispatch' }}" in batch
assert batch.count("python scripts/provider_parallel_sweep_plan_v1.py --mode audit --limit 44 --batch-size 5") == 1
assert "Run guarded provider batch acceptance" in batch
assert "Enforce batch acceptance result" in batch
# Fast's candidate materialization mutates checkout JS and the manifest before
# Deep. Restore the current catalogue JS as the only parent; do not make
# historical SHA equality a condition for starting a repair.
restored = batch.index("Restore current published JS before Brain")
brain_step = batch.index("Brain causal repair from this exact source-proof batch")
assert scoped < restored < brain_step < upload
assert "git restore --source=HEAD --worktree" in batch[restored:brain_step]
assert "projection_rows(Path(\"manifest.json\"),Path(\"vf/manifest.json\"))" in batch[restored:brain_step]
assert all(token in batch[restored:brain_step] for token in (
    "manifest.json", "vf/manifest.json", "no-anime/manifest.json",
    "vf-no-anime/manifest.json", "provider-overrides.json",
    "providers/ scripts/ engine_v2/ tests/", "latest_catalogue=true",
    "sha_selection=false",
))
assert "steps.restored.outcome == 'success'" in batch[brain_step:upload]
# A tracked historical quick-yield is fixture data, not a fresh result from
# the current Fast scope. Never upload it as a new provider playback proof.
assert "provider-v3-quick-yield.json" not in batch[upload:]

# One-off explicit 24-provider trigger is NOT the automatic source audit.
audit_plan = planner.plan(44, 5, mode="audit")
assert audit_plan["audit44"]["auditProviderCount"] == 44, audit_plan
assert audit_plan["audit44"]["sourceProofOnly"] is True
assert audit_plan["audit44"]["publicationAllowed"] is False
assert audit_plan["selectionMode"] == "audit-44-current-source-family-frontier"
assert all(len(row["providers"].split()) <= 5 for row in audit_plan["matrix"]["include"])
assert len(audit_plan["selectedProviders"]) == len(set(audit_plan["selectedProviders"]))
assert set(audit_plan["selectedProviders"]).isdisjoint({
    row["provider"] for row in audit_plan["audit44"]["blockedAuditProviders"]
})
assert '--mode audit --limit 44 --batch-size 5' in batch
assert 'max-parallel: 6' in batch
assert '--attempts 2' in batch and '--workers 3' in batch
assert '--focused-audit-followup' in batch
assert '--current-audit-cohort' in batch
assert 'FIELD_BRAIN_CURRENT_JS_RESTORED' in batch
assert '--health-concurrency 3' in batch
assert '--waves 2 --strict-wave-cap --focused-audit-followup' in batch
assert 'Brain causal repair from this exact source-proof batch' in batch
assert '--source-proof-report automation/provider-repair-fast-targeted.json' in batch
assert 'automation/provider-brain-audit-44-wave.json' in batch


# The historical audit remains a membership list, not a narrow status allowlist.
# Route-positive/novel regressions need current-JS Brain execution; WAF/client
# transport disagreements must stay in their own owner lane.
import json
import tempfile

with tempfile.TemporaryDirectory() as sandbox:
    root = Path(sandbox)
    original_audit, original_census = planner.AUDIT_44, planner.CENSUS
    members = [f"cohort-{i:02}" for i in range(44)]
    audit_rows = [
        f"| [`{provider}`](https://example.invalid/{provider}) | `catalogue-html` | **NO PROOF** |"
        for provider in members
    ]
    (root / "audit.md").write_text("\n".join(audit_rows) + "\n", encoding="utf-8")
    statuses = {
        members[0]: "ROUTE PROVEN",
        members[1]: "REGRESSION PROVIDER",
        members[2]: "CHAIN REACHED",
        members[3]: "NO PROOF",
        members[4]: "HARNESS MISMATCH",
        members[5]: "CLIENT TRANSPORT GAP",
    }
    (root / "status.json").write_text(json.dumps({
        "runId": "fixture",
        "providers": [
            {"provider": p, "status": statuses.get(p, "NO PROOF"),
             "dominantIssue": "provider_network_zero_result"}
            for p in members
        ],
    }), encoding="utf-8")
    planner.AUDIT_44, planner.CENSUS = root / "audit.md", root / "status.json"
    try:
        by_status = planner.audit_44_cohort(members, set(), 44)
    finally:
        planner.AUDIT_44, planner.CENSUS = original_audit, original_census
    chosen = by_status["ordered"]
    assert by_status["auditProviderCount"] == 44, by_status
    assert len(chosen) == 42 and len(by_status["blockedAuditProviders"]) == 2, by_status
    assert set(chosen).isdisjoint({members[4], members[5]}), by_status
    assert chosen.index(members[0]) < chosen.index(members[1]) < chosen.index(members[2]) < chosen.index(members[3]), chosen
    # A formerly green provider never re-enters Repair by virtue of its label.
    planner.AUDIT_44, planner.CENSUS = root / "audit.md", root / "status.json"
    try:
        guarded = planner.audit_44_cohort(members, {members[0]}, 44)
    finally:
        planner.AUDIT_44, planner.CENSUS = original_audit, original_census
    assert members[0] not in guarded["ordered"]

print(
    "provider parallel sweep projection scope passed "
    f"providers={len(planned_set)} global={len(global_only)} france_only={len(france_only)}"
)
