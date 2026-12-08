#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts/select_provider_repair_resume_scope.py"
WORKFLOW=(ROOT/".github/workflows/provider-recognition-repair-v6.yml").read_text(encoding="utf-8")
spec=importlib.util.spec_from_file_location("provider_repair_resume_scope",SCRIPT)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

status={
    "repairQueue":["a","b","c","d","new"],
    "lastRepairAttempt":{
        "runId":"10","sourceCensusRunId":"10-pre-repair","timeBudgetExhausted":True,
        "selectedProviders":["a","b","c","d"],
    },
}
report={
    "resumeRecommended":True,"sourceCensusRunId":"10-pre-repair",
    "timeBudgetExhausted":True,
    "selectedProviders":["a","b","c","d"],"processedProviders":["a","b"],
    "unvisitedProviders":["c","d"],
}
targets,reason=mod.select_resume_targets(status,report)
assert targets==["c","d"] and reason=="resume-current-unvisited",(targets,reason)

resolved={**status,"repairQueue":["a","b","d","new"]}
targets,reason=mod.select_resume_targets(resolved,report)
assert targets==["d"] and reason=="resume-current-unvisited",(targets,reason)

# Fast Repair can reach its strict causal-family wave cap while an unvisited
# sibling remains. This is coverage debt, not a failed/accepted provider and
# not a reason to run already-visited representatives again.
wave_capped={
    **report,
    "timeBudgetExhausted":False,
    "strictWaveCap":True,
    "requestedWaves":3,
    "effectiveWaves":3,
    "noProgressReason":"unvisited_provider_wave_cap",
}
wave_status={
    **status,
    "lastRepairAttempt":{
        **status["lastRepairAttempt"],
        "timeBudgetExhausted":False,
        "noProgressReason":"unvisited_provider_wave_cap",
    },
}
targets,reason=mod.select_resume_targets(wave_status,wave_capped)
assert targets==["c","d"] and reason=="resume-current-unvisited",(targets,reason)
for bad in (
    {**wave_capped,"strictWaveCap":False},
    {**wave_capped,"requestedWaves":4},
    {**wave_capped,"effectiveWaves":False},
    {**wave_capped,"requestedWaves":True},
    {**wave_capped,"noProgressReason":"experiment_variants_exhausted"},
    {**wave_capped,"timeBudgetExhausted":True},
    {**wave_capped,"unvisitedProviders":["a"]},
    {**wave_capped,"resumeRecommended":False},
):
    targets,_=mod.select_resume_targets(wave_status,bad)
    assert targets==[],(bad,targets)
targets,_=mod.select_resume_targets(
    {**wave_status,"lastRepairAttempt":{**wave_status["lastRepairAttempt"],
      "noProgressReason":"experiment_variants_exhausted"}},
    wave_capped,
)
assert targets==[],targets
targets,_=mod.select_resume_targets(status,wave_capped)
assert targets==[],targets

for bad in (
    {**report,"resumeRecommended":False},
    {**report,"sourceCensusRunId":"stale"},
    {**report,"selectedProviders":["a","b","c"]},
    {**report,"processedProviders":["a","b","c"],"unvisitedProviders":["c","d"]},
):
    targets,_=mod.select_resume_targets(status,bad)
    assert targets==[],(bad,targets)

assert "target_providers:" in WORKFLOW
assert 'TARGET_PROVIDERS: ${{ inputs.target_providers || \'\' }}' in WORKFLOW
assert "select_provider_repair_resume_scope.py" in WORKFLOW
assert '-f target_providers="$unvisited_csv"' in WORKFLOW
assert "FIELD_CANONICAL_REPAIR_RESUME_SCOPE" in WORKFLOW
assert "target_provider and target_providers are mutually exclusive" in WORKFLOW

print("Provider Repair deterministic resume scope contract passed")
