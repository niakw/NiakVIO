#!/usr/bin/env python3
"""Domain refresh publication races: only evidence, never executable drift."""
from __future__ import annotations
import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "domain_evidence_gate",ROOT/"scripts/domain_refresh_publication_drift_gate.py")
assert spec and spec.loader
gate=importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
safe=[
    "M\t.github/triggers/release-finalize.json",
    "M\t.github/triggers/domain-refresh",
    "M\tMEMORY.md",
    "M\tPROVIDER_CENSUS_STATUS.md",
    "M\tavailability-history.json",
    "M\tavailability-report.json",
    "M\tautomation/provider-census-all-status-latest.json",
    "M\tautomation/provider-census-sharded-latest-summary.json",
    "M\tautomation/current-bytes-full-provider-census-latest-summary.json",
    "M\tautomation/PROVIDER-HISTORY-MATRIX.md",
    "M\tautomation/provider-history-matrix.json",
    "M\tautomation/provider-repair-difficulty-latest.json",
    "M\tdocs/PROVIDER_REPAIR_DIFFICULTY.md",
    "A\tautomation/current-bytes-full-provider-census-44221592944.json",
    "A\tautomation/current-bytes-full-provider-census-44221592944-summary.json",
    "A\tautomation/provider-repair-batch-plan-44221592944.json",
    "M\tautomation/provider-repair-batch-refined-latest.json",
    "M\tautomation/provider-route-proof-lkg.json",
    "M\tautomation/provider-targeted-regression-recovery-latest.json",
    "M\tautomation/brain-llm-force-memory.json",
    "M\tautomation/brain-android-tv-emulator-history.json",
    "A\tautomation/hosted-repair-evidence/42364560525.json",
    "A\tautomation/hosted-repair-evidence/42364560525-evaluation.json",
    "A\tautomation/hosted-repair-evidence/42364560525-http-observation.json",
    "A\tautomation/hosted-repair-evidence/42364560525-mutations.json",
    "A\tautomation/hosted-repair-evidence/42364560525-player-markup.json",
    "A\tautomation/provider-onboarding-pending-census-43598921818.json",
    "A\tautomation/provider-onboarding-pending-status-43598921818.json",
    "M\tautomation/provider-onboarding-pending-census-latest.json",
    "M\tautomation/provider-onboarding-pending-status-latest.json",
]
assert {"availability-history.json","availability-report.json"} <= gate.SAFE_FILES
assert {"automation/PROVIDER-HISTORY-MATRIX.md", "automation/provider-history-matrix.json", "automation/provider-repair-difficulty-latest.json"} <= gate.SAFE_FILES
assert gate.classify_drift(safe) == (True, [])
assert gate.classify_drift(["automation/provider-census-status.json"]) == (True, [])
for bad in (
    "M\tautomation/hosted-repair-evidence/42364560525.json",
    "D\tautomation/hosted-repair-evidence/42364560525.json",
    "automation/hosted-repair-evidence/42364560525.json",
    "A\tautomation/hosted-repair-evidence/42364560525-provider.js",
    "A\tautomation/hosted-repair-evidence/42364560525-context.json",
    "M\tautomation/provider-route-recovery-v5.json",
    "M\tprovider-overrides.json",
    "M\tproviders/4khdhub.js",
    "M\tscripts/provider_worker.cjs",
    "M\t.github/workflows/domain-refresh.yml",
    "D\tprovider-bases/demo.js",
):
    ok,rejected=gate.classify_drift(safe+[bad])
    assert not ok and bad in rejected, (bad,ok,rejected)
print("DOMAIN_REFRESH_RACE_EVIDENCE_CONTRACT_OK append_only=true provider_mutation=blocked")
