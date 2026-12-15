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
# Difficulty is advisory; malformed historical observations cannot
# falsely penalize providers or break scoring of the entire cohort.
base_census = {"runId": "123", "triggerSha": "a" * 40,
               "repairQueue": ["demo"], "brainQueue": [],
               "providers": [{"provider": "demo", "status": "NO PROOF",
                              "dominantIssue": "provider_network_zero_result",
                              "testedThisRun": True}]}
base_plan = {"sourceRunId": "123", "sourceTriggerSha": "a" * 40, "groups": []}
for invalid in (True, False, 2.0, 2.5, "500", "junk", [], {}, None, -7):
    history = {"providers": {"demo": {"repairObservations": invalid}}}
    test_row = mod.rank(base_census, base_plan, history, {})["providers"][0]
    assert test_row["historicalRepairObservations"] == 0, invalid
    assert test_row["difficulty"] == mod.grade(base_census["providers"][0], 0), invalid
    assert test_row["certifiedNewRepair"] is False
good = mod.rank(base_census, base_plan,
                {"providers": {"demo": {"repairObservations": 500}}}, {})["providers"][0]
assert good["historicalRepairObservations"] == 500
assert good["difficulty"] >= test_row["difficulty"]

# Distinguish an independently updated handoff/proof ledger from an
# inconsistent snapshot on the EXACT SAME ranking inputs. This guards
# against a Fast Repair preflight failure after unrelated census commits.
with_same_inputs = mod.rank(base_census, base_plan, {}, {})
recomputed = mod.rank(base_census, base_plan, {}, {})
assert with_same_inputs["sourceRankInputsSha256"] == recomputed["sourceRankInputsSha256"]
changed_handoff = mod.rank(base_census, base_plan, {"providers": {"demo": {"repairObservations": 500}}}, {})
assert changed_handoff["sourceCensusRunId"] == with_same_inputs["sourceCensusRunId"]
assert changed_handoff["sourceCensusSha"] == with_same_inputs["sourceCensusSha"]
assert changed_handoff["sourceRankInputsSha256"] != with_same_inputs["sourceRankInputsSha256"]
changed_evidence = mod.rank(base_census, base_plan, {}, {"observations": {"demo": {"kind": "cross_client_divergence"}}})
assert changed_evidence["sourceRankInputsSha256"] != with_same_inputs["sourceRankInputsSha256"]
assert changed_evidence["productionMutationAuthority"] is False
assert changed_evidence["certifiedNewRepairCount"] == 0
snapshot = load("automation/provider-repair-difficulty-latest.json")
# A census may commit asynchronously after this particular code SHA.
# Fast Repair correctly falls back to fresh census scoring until the next
# sharded-census regeneration; stale note artifacts may not grant authority.
same_source=(snapshot["sourceCensusRunId"]==data["sourceCensusRunId"]
             and snapshot["sourceCensusSha"]==data["sourceCensusSha"]
             and snapshot.get("sourceRankInputsSha256") == data["sourceRankInputsSha256"])
if same_source:
    assert snapshot["providerCount"] == data["providerCount"]
    assert snapshot["quickQualificationCohort"] == data["quickQualificationCohort"]
    assert {r["provider"]:r["difficulty"] for r in snapshot["providers"]} == {r["provider"]:r["difficulty"] for r in data["providers"]}
else:
    assert snapshot["publicationAllowed"] is False
    assert snapshot["productionMutationAuthority"] is False
    assert all(not row["certifiedNewRepair"] for row in snapshot["providers"])
    print("FIELD_PROVIDER_DIFFICULTY_SNAPSHOT stale=true live_census_scoring_required=true")
# Native qualification must not be crowded out by old URL-only Fast attempts.
# These fixtures are provider-neutral and do not authorize any repair/publication.
synthetic_census = {
    "runId": "123", "triggerSha": "a" * 40,
    "repairQueue": [], "brainQueue": [],
    "providers": [
        {"provider": "refresh", "status": "PROOF REFRESH REQUIRED", "dominantIssue": "provider_returned_streams", "testedThisRun": True},
        {"provider": "candidate", "status": "CANDIDATE OK", "dominantIssue": "provider_returned_streams", "testedThisRun": True},
        {"provider": "new-chain-media", "status": "CHAIN REACHED", "dominantIssue": "provider_returned_streams", "testedThisRun": True},
        {"provider": "old-chain-media", "status": "CHAIN REACHED", "dominantIssue": "provider_returned_streams", "testedThisRun": False},
        {"provider": "quick-provisional", "status": "CHAIN REACHED", "dominantIssue": "provider_network_zero_result", "testedThisRun": True},
        {"provider": "historical-url-count", "status": "NO PROOF", "dominantIssue": "provider_network_zero_result", "testedThisRun": True},
        {"provider": "broken-js", "status": "PROVIDER JS BROKEN", "dominantIssue": "provider_returned_streams", "testedThisRun": True},
        {"provider": "disabled", "status": "DISABLED", "dominantIssue": "provider_returned_streams", "testedThisRun": True},
        {"provider": "full-control", "status": "FULL OK", "dominantIssue": "none", "testedThisRun": False},
    ],
}
synthetic_plan = {"sourceRunId": "123", "sourceTriggerSha": "a" * 40, "groups": []}
synthetic_evidence = {"observations": {
    "quick-provisional": {"kind": "provisional_quick"},
    "historical-url-count": {"kind": "non_verified_fast_streams"},
}}
quick = mod.rank(synthetic_census, synthetic_plan, {}, synthetic_evidence)
assert set(quick["quickQualificationCohort"]) == {
    "refresh", "candidate", "new-chain-media", "quick-provisional"
}, quick["quickQualificationCohort"]
assert quick["quickQualificationCohort"][:2] == ["refresh", "candidate"]
assert next(row for row in quick["providers"] if row["provider"] == "historical-url-count")["nextAction"] == "lookup-to-player"
assert quick["certifiedNewRepairCount"] == 0
assert quick["publicationAllowed"] is False
# Ordinary sharded census uses a numeric run ID; an exact-current Retest
# stores the same run with a narrowly tagged "-retest" identifier. Both
# must be accepted without relaxing plan/run or source SHA attestation.
retest_census = {**synthetic_census, "runId": "123-retest"}
retest_plan = {**synthetic_plan, "sourceRunId": "123-retest"}
retest_rank = mod.rank(retest_census, retest_plan, {}, synthetic_evidence)
assert retest_rank["sourceCensusRunId"] == "123-retest"
assert retest_rank["sourceBatchPlanRunId"] == "123-retest"
assert retest_rank["publicationAllowed"] is False
# A post-Repair candidate census is generated by the canonical Repair
# pipeline and retains its exact parent SHA. Difficulty is advisory only.
post_candidate_run = "123-post-repair-candidate"
post_candidate_census = {**synthetic_census, "runId": post_candidate_run}
post_candidate_plan = {**synthetic_plan, "sourceRunId": post_candidate_run}
post_candidate_rank = mod.rank(
    post_candidate_census, post_candidate_plan, {}, synthetic_evidence,
)
assert post_candidate_rank["sourceCensusRunId"] == post_candidate_run
assert post_candidate_rank["sourceBatchPlanRunId"] == post_candidate_run
assert post_candidate_rank["sourceCensusSha"] == "a" * 40
assert post_candidate_rank["certifiedNewRepairCount"] == 0
assert post_candidate_rank["publicationAllowed"] is False
for bad_plan, bad_sha in (
    ("123", "a" * 40),
    ("124-post-repair-candidate", "a" * 40),
    (post_candidate_run, "b" * 40),
):
    try:
        mod.rank(post_candidate_census,
                 {**post_candidate_plan, "sourceRunId": bad_plan, "sourceTriggerSha": bad_sha},
                 {}, synthetic_evidence)
    except ValueError:
        pass
    else:
        raise AssertionError("unscoped post-repair-candidate plan accepted")
for bad_run in ("123-dev", "retest-123", "123-retest-retest", "123-post-repair-candidate-retest", "123-pre-repair", "latest", ""):
    try:
        mod.rank({**retest_census, "runId": bad_run}, retest_plan, {}, synthetic_evidence)
    except ValueError:
        pass
    else:
        raise AssertionError("untrusted census source run was accepted: " + bad_run)
for bad_plan in ("123", "999-retest", ""):
    try:
        mod.rank(retest_census, {**retest_plan, "sourceRunId": bad_plan}, {}, synthetic_evidence)
    except ValueError:
        pass
    else:
        raise AssertionError("mismatched batch source run was accepted: " + bad_plan)
for bad_sha in ("g" * 40, "a" * 39, "1234"):
    try:
        mod.rank({**retest_census, "triggerSha": bad_sha}, retest_plan, {}, synthetic_evidence)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid census source SHA was accepted")
try:
    mod.rank(retest_census, {**retest_plan, "sourceTriggerSha": "b" * 40}, {}, synthetic_evidence)
except ValueError:
    pass
else:
    raise AssertionError("different source SHA was accepted")
print("FIELD_PROVIDER_DIFFICULTY_RETEST_SOURCE_CONTRACT_OK tagged_retest=true exact_sha=true")
print("FIELD_PROVIDER_DIFFICULTY_FAST_COHORT stale_url_excluded=true current_media_selected=true disabled_excluded=true")
print("FIELD_PROVIDER_DIFFICULTY_CONTRACT_OK rows=%d current_sha=true repair_scope_unchanged=true" % data["providerCount"])
