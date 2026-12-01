#!/usr/bin/env python3
"""Difficulty ranking never creates positive playback or new Repair scope."""
from pathlib import Path
import importlib.util
import json
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("rank_provider_repair_difficulty", ROOT/"scripts/rank_provider_repair_difficulty.py")
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
load=lambda p: json.loads((ROOT/p).read_text(encoding="utf-8"))
data = mod.rank(
    load("automation/provider-census-status.json"),
    load("automation/provider-repair-batch-plan-latest.json"),
    load("automation/provider-repair-learn-handoff-v1.json"),
    load("automation/provider-difficulty-evidence-v1.json"),
)
assert len(data["providers"]) == data["providerCount"] == len({row["provider"] for row in data["providers"]})
assert data["certifiedNewRepairCount"] == 0
assert data["publicationAllowed"] is False and data["productionMutationAuthority"] is False
assert all(1 <= row["difficulty"] <= 10 and not row["certifiedNewRepair"] for row in data["providers"])
assert all(row["nextAction"] == "disabled-rediscovery" for row in data["providers"] if row["status"] == "DISABLED")
assert all(row["nextAction"] == "monitor-only" for row in data["providers"] if row["status"] == "FULL OK")
assert set(data["repairQueueByDifficulty"]) == set(load("automation/provider-census-status.json")["repairQueue"])
assert set(data["quickQualificationCohort"]) <= {row["provider"] for row in data["providers"]}
assert len(data["quickQualificationCohort"]) <= 10
assert mod.grade({"status":"CHAIN REACHED","dominantIssue":"provider_network_zero_result","evidenceDepth":["movie=chain_reached"]}) < mod.grade({"status":"CHAIN REACHED","dominantIssue":"provider_waf_challenge","evidenceDepth":["movie=chain_reached"]})
assert mod.grade({"status":"DISABLED"}) >= 8
assert mod.grade({"status":"FULL OK"}) == 1
assert mod.grade({"status":"CHAIN REACHED"},proof={"kind":"provisional_quick"}) <= 4
assert "sourceCensusSha" in data and len(data["sourceCensusSha"]) == 40
snapshot = load("automation/provider-repair-difficulty-latest.json")
# A census may commit asynchronously after this particular code SHA.
# Fast Repair correctly falls back to fresh census scoring until the next
# sharded-census regeneration; stale note artifacts may not grant authority.
same_source=(snapshot["sourceCensusRunId"]==data["sourceCensusRunId"]
             and snapshot["sourceCensusSha"]==data["sourceCensusSha"])
if same_source:
    assert snapshot["providerCount"] == data["providerCount"]
    assert snapshot["quickQualificationCohort"] == data["quickQualificationCohort"]
    assert {r["provider"]:r["difficulty"] for r in snapshot["providers"]} == {r["provider"]:r["difficulty"] for r in data["providers"]}
else:
    assert snapshot["publicationAllowed"] is False
    assert snapshot["productionMutationAuthority"] is False
    assert all(not row["certifiedNewRepair"] for row in snapshot["providers"])
    print("FIELD_PROVIDER_DIFFICULTY_SNAPSHOT stale=true live_census_scoring_required=true")
print("FIELD_PROVIDER_DIFFICULTY_CONTRACT_OK rows=%d current_sha=true repair_scope_unchanged=true" % data["providerCount"])
