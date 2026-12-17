#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "provider_repair_learn_handoff_v1.py"
spec = importlib.util.spec_from_file_location("handoff", SCRIPT)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

# A corrupt historical count never fabricates a Repair/Learning observation.
from brain_counter_contract import typed_nonnegative_count
for invalid in (None, True, False, 2.0, 2.5, "21", "bad", [], {}, -1):
    assert typed_nonnegative_count(invalid, 9999) == 0, invalid
assert typed_nonnegative_count(19, 9999) == 19
assert typed_nonnegative_count(10000, 9999) == 9999
try:
    typed_nonnegative_count(1, True)
except ValueError:
    pass
else:
    raise AssertionError("boolean limit cannot become a bound")

base = {
    "schemaVersion": 1,
    "providers": {
        "old-red": {"owner": "LEARN", "status": "pending", "reason": "target-not-verified", "repairObservations": 2},
        "resolved-now": {"owner": "LEARN", "status": "pending", "reason": "target-not-verified", "repairObservations": 1},
    },
}
summary = {
    "targetedProviders": ["NEW_RED", "resolved-now", "PARTIAL_GREEN"],
    "verifiedProviders": ["resolved-now", "PARTIAL_GREEN"],
    "lostUpstreamPositivePairs": [["NEW_RED", "movie"], ["NEW_RED", "tv"], ["PARTIAL_GREEN", "tv"]],
    "maxAttemptsPerTask": 3,
}
merged = module.merge_summary(base, summary, run_id="12345")
assert set(merged["providers"]) == {"new-red", "old-red", "partial-green"}, merged
row = merged["providers"]["new-red"]
assert row["reason"] == "lost-upstream-positive" and row["mediaTypes"] == ["movie", "tv"]
partial = merged["providers"]["partial-green"]
assert partial["reason"] == "lost-upstream-positive" and partial["mediaTypes"] == ["tv"]
assert merged["providers"].get("resolved-now") is None
assert row["lastRepairRunId"] == "12345" and row["publicationAllowed"] is False
serialized = json.dumps(merged).casefold()
for forbidden in ("http://", "https://", "authorization", "cookie", "requestbody"):
    assert forbidden not in serialized
with tempfile.TemporaryDirectory() as td:
    path = Path(td) / "handoff.json"
    module.write(path, merged)
    assert module.load(path)["providerCount"] == 3


# Quarantine malformed persisted counters, but count the actual new
# targeted handoff once. Malformed requested attempts do not become proof.
for malformed in (True, False, 3.5, 3.0, "500", "bad", [], {}, None, -5):
    prior = {"providers": {"fresh": {"repairObservations": malformed}}}
    run = {"targetedProviders": ["fresh"], "verifiedProviders": [],
           "maxAttemptsPerTask": malformed}
    got = module.merge_summary(prior, run, run_id="321")["providers"]["fresh"]
    assert got["repairObservations"] == 1, malformed
    assert got["lastRepairAttemptsPerTask"] == 0, malformed
    assert got["publicationAllowed"] is False
bounded = module.merge_summary(
    {"providers": {"fresh": {"repairObservations": 9999}}},
    {"targetedProviders": ["fresh"], "maxAttemptsPerTask": 500},
)["providers"]["fresh"]
assert bounded["repairObservations"] == 9999
assert bounded["lastRepairAttemptsPerTask"] == 20

fast_summary = {
    "sourceCensusRunId": "run-current",
    "sourceCensusSha": "a" * 40,
    "selectedProviders": ["EXHAUSTED", "remaining-one", "fixed-now"],
    "validatedProviders": ["fixed-now"],
    "brainDeferredLearningProviders": ["EXHAUSTED"],
    "brainRemainingProviders": ["remaining-one"],
    "learnHandoffProviders": ["EXHAUSTED", "remaining-one"],
    "brainLearningPreferredHandoffs": {
        "exhausted": {
            "profile": "media_response_shape_inference_v1",
            "failureClass": "media_extraction_gap",
            "reason": "search_candidate_reached_successful_player_response_without_terminal_media",
            "sourceProfile": "search_contract_inference_v1",
            "deepestStage": "player",
            "providerRequestCount": 54,
            "successfulProviderRequestCount": 54,
            "successfulPlayerResponseCount": 12,
            "playerResponseKinds": ["json", "PRIVATE"],
            "providerRequestDelta": 30,
            "successfulProviderRequestDelta": 30,
            "successfulPlayerResponseDelta": 12,
            "newPlayerResponseKinds": ["json", "PRIVATE"],
            "playerResponseFields":[
                "results:array","results[].servers:array",
                "results[].servers[].embed:string","results[].token:string",
            ],
            "newPlayerResponseFields":[
                "results[].servers[].embed:string","results[].session:string",
            ],
        },
        "remaining-one": {
            "profile": "https://must-not-survive.invalid",
            "failureClass": "media_extraction_gap",
            "reason": "search_candidate_reached_successful_player_response_without_terminal_media",
        },
    },
}
fast = module.merge_summary({"schemaVersion":1,"providers":{}}, fast_summary, run_id="777")
# Regression: the real #49528654370 Census id has a long suffix.
# The old 32-byte truncation made Learning #49529774139 reject its exact
# Fast child with historical_census_source_mismatch despite a matching SHA.
complete_census_id = "49526363132-post-repair-candidate"
assert len(complete_census_id) > 32
long_run = module.merge_summary(
    {"schemaVersion": 1, "providers": {}},
    {**fast_summary, "sourceCensusRunId": complete_census_id},
    run_id="49528654370",
)
for provider in ("exhausted", "remaining-one"):
    assert long_run["providers"][provider]["sourceCensusRunId"] == complete_census_id
    assert long_run["providers"][provider]["publicationAllowed"] is False
assert module.merge_summary(long_run,
    {**fast_summary, "sourceCensusRunId": complete_census_id},
    run_id="49528654370") == long_run
for unsafe in ("x" * 97, "https://unsafe.example", "../other", "with spaces", True, None):
    malformed = module.merge_summary(
        {"schemaVersion": 1, "providers": {}},
        {**fast_summary, "sourceCensusRunId": unsafe},
        run_id="49528654370",
    )
    assert malformed["providers"]["exhausted"]["sourceCensusRunId"] == "", unsafe

assert set(fast["providers"]) == {"exhausted", "remaining-one"}, fast
# Real Fast 48353608684 processed 10/10 but did not transfer six
# already-executed unresolved providers at budget exhaustion. Preserve the
# distinction between strategy exhaustion and a timed-out source experiment.
budget_summary = {
    "sourceCensusRunId": "48344433874",
    "sourceCensusSha": "a" * 40,
    "selectedProviders": [f"provider-{i}" for i in range(10)],
    "validatedProviders": [],
    "brainDeferredLearningProviders": [f"provider-{i}" for i in range(10)],
    "brainBudgetLearningHandoffProviders": [f"provider-{i}" for i in range(6)],
    "brainTimeBudgetExhausted": True,
    "brainRemainingProviders": [],
    "learnHandoffProviders": [f"provider-{i}" for i in range(10)],
}
budget_registry=module.merge_summary(
    {"schemaVersion": 1, "providers": {}}, budget_summary, run_id="48353608684"
)
assert budget_registry["providerCount"] == 10, budget_registry
for i in range(10):
    row=budget_registry["providers"][f"provider-{i}"]
    assert row["reason"] == ("brain-unresolved" if i < 6 else "brain-strategy-exhausted"), row
    assert row["sourceLane"]=="FAST_REPAIR" and row["publicationAllowed"] is False
    assert row["lastRepairRunId"]=="48353608684"
# A forged budget subset without an actual timeout must not rewrite reasons.
not_timed_out=module.merge_summary(
    {"providers": {}}, {**budget_summary, "brainTimeBudgetExhausted": False},
    run_id="48353608685",
)
assert all(row["reason"] == "brain-strategy-exhausted"
           for row in not_timed_out["providers"].values())

assert fast["providers"]["exhausted"]["preferredProfile"]=="media_response_shape_inference_v1",fast
assert fast["providers"]["exhausted"]["preferredFailureClass"]=="media_extraction_gap",fast
assert fast["providers"]["exhausted"]["preferredDeepestStage"]=="player",fast
assert fast["providers"]["exhausted"]["preferredProviderRequestDelta"]==30,fast
assert fast["providers"]["exhausted"]["preferredSuccessfulPlayerResponseCount"]==12,fast
assert fast["providers"]["exhausted"]["preferredPlayerResponseKinds"]==["json"],fast
assert fast["providers"]["exhausted"]["preferredSuccessfulPlayerResponseDelta"]==12,fast
assert fast["providers"]["exhausted"]["preferredNewPlayerResponseKinds"]==["json"],fast
assert fast["providers"]["exhausted"]["preferredPlayerResponseFields"]==[
    "results:array","results[].servers:array","results[].servers[].embed:string",
],fast
assert fast["providers"]["exhausted"]["preferredNewPlayerResponseFields"]==[
    "results[].servers[].embed:string",
],fast
assert "preferredProfile" not in fast["providers"]["remaining-one"],fast
assert "http" not in json.dumps(fast).casefold(),fast

# Persist sanitized expert evidence of executable player-script debt. A stale
# run may not grant publication, replay or current-byte authority by itself.
script_summary = {
    "sourceCensusRunId": "census-script-v1",
    "sourceCensusSha": "a" * 40,
    "selectedProviders": ["script-representative"],
    "validatedProviders": [],
    "brainDeferredLearningProviders": ["script-representative"],
    "learnHandoffProviders": ["script-representative"],
    "brainLearningPreferredHandoffs": {
        "script-representative": {
            "profile": "external_player_script_request_bootstrap_v1",
            "failureClass": "media_extraction_gap",
            "reason": "player_html_has_unfetched_same_origin_script_resources",
            "sourceProfile": "adaptive_runtime_recovery",
            "deepestStage": "player",
            "providerRequestCount": 292,
            "successfulProviderRequestCount": 288,
            "successfulPlayerResponseCount": 80,
            "providerRequestDelta": 197,
            "successfulProviderRequestDelta": 193,
            "successfulPlayerResponseDelta": 80,
            "playerResponseKinds": ["html"],
            "playerScriptResourceCount": 80,
            "playerScriptResourceDelta": 80,
            "externalScriptBootstrapRequestCount": 0,
            "externalScriptBootstrapRequestDelta": 0,
            "playerScriptResourceOrigins": ["same_origin", "cross_origin", "https://must-not-persist.invalid"],
            "proofAuthority": False,
            "publicationAuthority": False,
        },
    },
}
script_result = module.merge_summary({"providers": {}}, script_summary, run_id="46677392411")
script_row = script_result["providers"]["script-representative"]
assert script_row["preferredProfile"] == "external_player_script_request_bootstrap_v1"
assert script_row["preferredFailureClass"] == "media_extraction_gap"
assert script_row["preferredReason"] == "player_html_has_unfetched_same_origin_script_resources"
assert script_row["preferredPlayerScriptResourceCount"] == 80
assert script_row["preferredPlayerScriptResourceDelta"] == 80
assert script_row["preferredExternalScriptBootstrapRequestCount"] == 0
assert script_row["preferredPlayerScriptResourceOrigins"] == ["cross_origin", "same_origin"]
assert script_row["publicationAllowed"] is False
assert "https://" not in json.dumps(script_result).casefold()


# Source-pinned Fast hints survive only unchanged *published* provider bytes.
# Reusing an old census is permissible for hypothesis ordering, not publication.
import hashlib
with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    (root / "providers").mkdir()
    (root / "vf").mkdir()
    (root / "providers/source-pinned.js").write_bytes(b"published-original-v1")
    (root / "manifest.json").write_text(json.dumps({
        "scrapers":[{"id":"SOURCE_PINNED","enabled":True,
                      "filename":"providers/source-pinned.js"}]
    }))
    (root / "vf/manifest.json").write_text('{"scrapers":[]}')
    pinned_summary = {
        "sourceCensusRunId":"56780","sourceCensusSha":"a"*40,
        "selectedProviders":["source_pinned"],
        "validatedProviders":[],
        "brainDeferredLearningProviders":["source-pinned"],
        "learnHandoffProviders":["source-pinned"],
        "brainObservedInitialParentSha256ByProvider":{
            "source-pinned":hashlib.sha256(b"published-original-v1").hexdigest(),
        },
        "brainLearningPreferredHandoffs":{
            "source-pinned":{
                "profile":"external_player_script_request_bootstrap_v1",
                "failureClass":"media_extraction_gap",
                "reason":"player_html_has_unfetched_same_origin_script_resources",
                "playerScriptResourceCount":4,
                "playerScriptResourceOrigins":["same_origin"],
                "proofAuthority":False,"publicationAuthority":False,
            },
        },
    }
    source_bound = module.merge_summary(
        {"schemaVersion":1,"providers":{}}, pinned_summary,
        run_id="999", root=root,
    )
    pinned_row=source_bound["providers"]["source-pinned"]
    assert pinned_row["sourceProviderArtifactSha256"]==hashlib.sha256(
        b"published-original-v1").hexdigest()
    assert pinned_row["preferredProfile"]=="external_player_script_request_bootstrap_v1"
    assert pinned_row["publicationAllowed"] is False
    # The producer must preserve safe executed script/continuation counters
    # so a later exact-parent Learning run can order the next Bloc correctly.
    continuation_payload={**pinned_summary,"brainLearningPreferredHandoffs":{
        "source-pinned":{
            "profile":"player_response_continuation_v1",
            "failureClass":"media_extraction_gap",
            "reason":"external_player_script_http_2xx_without_executed_continuation",
            "sourceProfile":"external_player_script_request_bootstrap_v1",
            "externalScriptBootstrapTwoXxCount":8,
            "playerContinuationRequestCount":0,
            "requestUrl":"https://hidden.invalid?token=redacted",
        },
    }}
    persisted=module.merge_summary(
        {"schemaVersion":1,"providers":{}},continuation_payload,
        run_id="999",root=root,
    )["providers"]["source-pinned"]
    assert persisted["preferredExternalScriptBootstrapTwoXxCount"]==8,persisted
    assert persisted["preferredPlayerContinuationRequestCount"]==0,persisted
    assert "hidden.invalid" not in json.dumps(persisted)
    assert persisted["sourceProviderArtifactSha256"]==pinned_row["sourceProviderArtifactSha256"]

    wrong_parent=module.merge_summary(
        {"schemaVersion":1,"providers":{}},
        {**pinned_summary, "brainObservedInitialParentSha256ByProvider":{"source-pinned":"f"*64}},
        run_id="999",root=root,
    )
    assert "sourceProviderArtifactSha256" not in wrong_parent["providers"]["source-pinned"]
    no_parent=module.merge_summary(
        {"schemaVersion":1,"providers":{}},
        {k:v for k,v in pinned_summary.items() if k!="brainObservedInitialParentSha256ByProvider"},
        run_id="999",root=root,
    )
    assert "sourceProviderArtifactSha256" not in no_parent["providers"]["source-pinned"]
    (root / "providers/source-pinned.js").write_bytes(b"changed-v2")
    mutated=module.merge_summary(
        {"schemaVersion":1,"providers":{}}, pinned_summary,
        run_id="1000", root=root,
    )
    assert "sourceProviderArtifactSha256" not in mutated["providers"]["source-pinned"]
    no_source=module.merge_summary(
        {"schemaVersion":1,"providers":{}},
        {**pinned_summary,"sourceCensusSha":""},
        run_id="999", root=root,
    )
    assert "sourceProviderArtifactSha256" not in no_source["providers"]["source-pinned"]

# One completed Fast/Remat run may be ingested from workflow_run and later
# replayed by an explicit source-pinned trigger. Duplicate receipts must
# enrich sanitized fields without increasing the count of distinct attempts.
once = module.merge_summary({"schemaVersion": 1, "providers": {}}, fast_summary, run_id="777")
twice = module.merge_summary(once, fast_summary, run_id="777")
assert twice == once, (once, twice)
next_run = module.merge_summary(twice, fast_summary, run_id="778")
assert next_run["providers"]["exhausted"]["repairObservations"] == (
    once["providers"]["exhausted"]["repairObservations"] + 1
), next_run
assert next_run["providers"]["exhausted"]["lastRepairRunId"] == "778"

# Fast Repair schema v2 may intentionally leave family siblings unvisited. The
# explicit handoff list is therefore authoritative even when brainRemaining
# still contains those siblings.
frontier_summary={
    "selectedProviders":["exhausted","sibling-unvisited"],
    "validatedProviders":[],
    "brainDeferredLearningProviders":["exhausted"],
    "brainRemainingProviders":["exhausted","sibling-unvisited"],
    "learnHandoffProviders":["exhausted"],
}
frontier=module.merge_summary({"schemaVersion":1,"providers":{}},frontier_summary,run_id="778")
assert set(frontier["providers"])=={"exhausted"},frontier
no_handoff=module.merge_summary(
    {"schemaVersion":1,"providers":{}},
    {**frontier_summary,"learnHandoffProviders":[]},
    run_id="779",
)
assert no_handoff["providers"]=={},no_handoff
assert no_handoff["providerCount"]==0,no_handoff
# A missing explicit handoff field preserves the legacy deferred/remaining
# compatibility path, whereas a present-but-empty list stays empty.
legacy_handoff=module.merge_summary(
    {"schemaVersion":1,"providers":{}},
    {key:value for key,value in frontier_summary.items()
     if key!="learnHandoffProviders"},
    run_id="780",
)
assert set(legacy_handoff["providers"])=={"exhausted","sibling-unvisited"},legacy_handoff
assert frontier["providers"]["exhausted"]["reason"]=="brain-strategy-exhausted",frontier
assert fast["providers"]["exhausted"]["reason"] == "brain-strategy-exhausted", fast
assert fast["providers"]["remaining-one"]["reason"] == "brain-unresolved", fast
assert "fixed-now" not in fast["providers"], fast
assert fast["providers"]["exhausted"]["sourceLane"] == "FAST_REPAIR"

remat_summary = {
    "sourceCensusRunId": "run-current",
    "sourceCensusSha": "a" * 40,
    "selectedProviders": ["FRENCH_MANGA", "strict-now", "no-candidate-proof"],
    "statusesAfterRemat": {
        "french-manga": "CANDIDATE OK",
        "strict-now": "FULL OK",
        "no-candidate-proof": "CANDIDATE OK",
    },
    "candidateReplayProvenance": {
        "french-manga": {
            "currentDataRematerialized": True,
            "historicalBrainProgramReplayed": False,
            "currentStrictRetestVerified": False,
            "nextRequiredAction": "locate_exact_candidate_program_or_reconstruct_via_Brain",
        },
        "strict-now": {
            "currentDataRematerialized": True,
            "historicalBrainProgramReplayed": True,
            "currentStrictRetestVerified": True,
            "nextRequiredAction": "",
        },
        "no-candidate-proof": {
            "currentDataRematerialized": True,
            "historicalBrainProgramReplayed": False,
            "currentStrictRetestVerified": False,
            "nextRequiredAction": "stay_in_remat",
        },
    },
    "before": {
        "french-manga": {"sha256": "c" * 64},
        "strict-now": {"sha256": "d" * 64},
        "no-candidate-proof": {"sha256": "e" * 64},
    },
    "publicationAllowed": False,
}
remat_base = {
    "schemaVersion": 1,
    "providers": {
        "strict-now": {"owner": "LEARN", "status": "pending", "reason": "old"},
        "no-candidate-proof": {"owner": "LEARN", "status": "pending", "reason": "keep-owner"},
    },
}
remat = module.merge_summary(remat_base, remat_summary, run_id="45908491517")
assert "strict-now" not in remat["providers"], remat
assert remat["providers"]["french-manga"]["reason"] == "remat-candidate-unverified", remat
assert remat["providers"]["french-manga"]["sourceLane"] == "REMAT_TEST", remat
assert remat["providers"]["french-manga"]["publicationAllowed"] is False
assert remat["providers"]["french-manga"]["sourceCensusRunId"] == "run-current"
assert remat["providers"]["french-manga"]["sourceCensusSha"] == "a" * 40
assert remat["providers"]["french-manga"]["sourceProviderArtifactSha256"] == "c" * 64
assert remat["providers"]["no-candidate-proof"]["reason"] == "keep-owner", remat
serialized_remat = json.dumps(remat).casefold()
for forbidden in ("http://", "https://", "authorization", "cookie", "requestbody",
                  "historicalcandidateproof", "executableprogramprovenance"):
    assert forbidden not in serialized_remat, forbidden

workflow = (ROOT / ".github/workflows/provider-repair-learn-handoff.yml").read_text(encoding="utf-8")
assert '"PROVIDERS - Remat Test"' in workflow
assert '"PROVIDERS - Fast Brain Repair"' in workflow
assert "repair-proof-artifacts/**/provider-fast-repair-summary.json" in workflow
assert "repair-proof-artifacts/**/provider-repair-fast-summary.json" in workflow
assert "scripts/import_parallel_brain_negatives.py" in workflow
assert "scripts/import_parallel_brain_followups.py" in workflow
assert "tests/parallel_repair_causal_handoff_test.py" in workflow
assert "tests/parallel_repair_negative_import_test.py" in workflow
assert "Provider Repair Parallel Batch Proof" in workflow
assert "Parallel Repair source must be completed" in workflow
assert "Fast Repair must finish successfully to hand off negative evidence" in workflow
# Explicit manual dispatch is still fail-closed in the source verifier. A
# completed-but-cancelled or failed automatic Fast run has no safe negative
# evidence to ingest; skip it before checkout rather than creating a false
# failed Learning handoff. Remat partial diagnosis remains eligible.
assert "github.event.workflow_run.name != 'PROVIDERS - Fast Brain Repair'" in workflow
assert "github.event.workflow_run.conclusion == 'success'" in workflow
assert "(github.event.workflow_run.name != 'Provider Repair Parallel Batch Proof' || github.event.workflow_run.event == 'workflow_dispatch')" in workflow
assert "github.event_name == 'workflow_dispatch' || github.event_name == 'push' || (" in workflow
assert "source_workflow=$observed_name" in workflow
assert "merge_completed_fast_repair_experiments.py" in workflow
assert "skipped=executable-or-provider-drift" in workflow
assert "automation/brain-repair-memory.json" in workflow
assert "head_branch //" in workflow

assert "workflow_dispatch:" in workflow and "source_run_id:" in workflow and "source_sha:" in workflow
assert "FIELD_PROVIDER_REPAIR_LEARN_HANDOFF_SOURCE" in workflow
assert "steps.source.outputs.run_id" in workflow
assert 'select(.name=="remat-test" and .conclusion=="success")' in workflow
assert "provider-remat-test-latest.json" in workflow
assert "pattern: provider-*-" in workflow

remat_workflow = (ROOT / ".github/workflows/provider-remat-test.yml").read_text(encoding="utf-8")
assert "dispatch-remat-learn-handoff" in remat_workflow
assert "actions: write" in remat_workflow
assert "gh workflow run provider-repair-learn-handoff.yml" in remat_workflow
assert '-f source_run_id="$GITHUB_RUN_ID"' in remat_workflow
assert '-f source_sha="$GITHUB_SHA"' in remat_workflow

print("provider repair/remat -> LEARN lane-aware handoff tests passed")
