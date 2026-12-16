#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_provider_fast_repair.py"
spec = importlib.util.spec_from_file_location("provider_fast_repair", SCRIPT)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# Status retention is NOT the current-byte retest gate. A FULL OK carried
# from history, a mismatched report, or an unverified positive must never be
# counted as a validated Brain repair.
retest_rows = [
    {"provider": "fresh", "status": "FULL OK", "testedThisRun": True},
    {"provider": "carried", "status": "FULL OK", "testedThisRun": False},
    {"provider": "not-verified", "status": "FULL OK", "testedThisRun": True},
    {"provider": "incomplete", "status": "CHAIN REACHED", "testedThisRun": True},
]
retest_state = {"runId": "123-retest", "triggerSha": "a" * 40, "providers": retest_rows}
retest_report = {
    "selected_providers": [row["provider"] for row in retest_rows],
    "verified_providers": ["fresh", "carried", "incomplete"],
    "verified_provider_count": 3,
}
retest_candidates = [row["provider"] for row in retest_rows]
verified = mod.current_retest_validated(
    retest_candidates, retest_state, retest_report, run_id="123-retest", sha="a" * 40,
)
assert verified == ["fresh"], verified
assert mod.current_retest_validated([], {}, {}, run_id="", sha="") == []
for stale_state, stale_report in (
    ({**retest_state, "runId": "old-retest"}, retest_report),
    ({**retest_state, "triggerSha": "b" * 40}, retest_report),
    (retest_state, {**retest_report, "verified_provider_count": 2}),
    (retest_state, {**retest_report, "verified_providers": ["fresh", "fresh", "carried"]}),
    (retest_state, {**retest_report, "verified_providers": ["fresh", "carried", "intruder"]}),
    (retest_state, {**retest_report, "selected_providers": ["fresh"]}),
    (retest_state, {**retest_report, "verified_providers": None}),
):
    try:
        mod.current_retest_validated(
            retest_candidates, stale_state, stale_report,
            run_id="123-retest", sha="a" * 40,
        )
    except ValueError:
        pass
    else:
        raise AssertionError("unscoped or stale retest evidence accepted")
assert "verified_provider_count" in SCRIPT.read_text(encoding="utf-8")
assert "testedThisRun" in SCRIPT.read_text(encoding="utf-8")

attempt_funnel = mod.brain_attempt_funnel({"waves": [{"batches": [{"brain": {
    "attemptDiagnostics": [
        {"provider": "controlled-one", "phase": "attempts", "status": "generated",
         "round": 1, "profile": "adaptive_runtime_recovery",
         "parentSha256": "a" * 64, "repairSha256": "b" * 64},
        {"provider": "controlled-one", "phase": "rejected", "status": "no_streams",
         "round": 1, "profile": "adaptive_runtime_recovery",
         "repairSha256": "b" * 64,
         "reasonCode": "required_category_playable_proof:movie"},
        {"provider": "controlled-two", "phase": "attempts", "status": "generated",
         "parentSha256": "", "repairSha256": "b" * 64},
        {"provider": "controlled-two", "phase": "rejected", "status": "degraded",
         "reasonCode": "https://private.invalid/?token=PRIVATE"},
    ],
}}]}], "acceptedProgramCompiledProviders": [], "acceptedRepairCount": 0})
assert attempt_funnel["generatedAttemptCount"] == 1, attempt_funnel
assert attempt_funnel["generatedProviders"] == ["controlled-one"]
assert attempt_funnel["rejectedAttemptCount"] == 1, attempt_funnel
assert attempt_funnel["unattributedRejectedAttemptCount"] == 1, attempt_funnel
assert attempt_funnel["generatedAndRejectedProviders"] == ["controlled-one"]
assert attempt_funnel["rejectedReasonCounts"] == {"required_category_playable_proof": 1}
assert attempt_funnel["compiledProgramCount"] == 0
assert attempt_funnel["validatedRepairCount"] == 0
assert attempt_funnel["publicationAuthority"] is False
assert "private.invalid" not in json.dumps(attempt_funnel)
assert mod.brain_attempt_funnel({})["generatedAttemptCount"] == 0
assert attempt_funnel["explorationOnlyAttemptCount"] == 0
assert attempt_funnel["withoutDispositionAttemptCount"] == 0

# Real ten-provider Fast Repair shape: 13 generated, 7 retested/rejected,
# 6 exact-child exploration progress events. A missing disposition is NOT an
# implicit success or a second negative, and a forged foreign digest is ignored.
rows = []
for number in range(13):
    provider = f"probe-{number}"
    digest = f"{number + 1:064x}"
    base = {"provider": provider, "round": 1,
            "profile": "adaptive_runtime_recovery", "repairSha256": digest}
    rows.append({**base, "phase": "attempts", "status": "generated",
                 "parentSha256": "a" * 64})
    if number < 7:
        rows.append({**base, "phase": "rejected", "status": "no_streams",
                     "reasonCode": "required_category_playable_proof:movie"})
    else:
        rows.append({**base, "phase": "exploration_progress", "status": "",
                     "reasonCode": "sandbox_diagnostic_progress"})
        rows.append({**base, "phase": "exploration_progress", "status": "",
                     "reasonCode": "sandbox_diagnostic_progress"})
rows.append({"provider": "probe-12", "round": 1,
             "profile": "adaptive_runtime_recovery", "repairSha256": "f" * 64,
             "phase": "exploration_progress", "reasonCode": "sandbox_diagnostic_progress"})
funnel = mod.brain_attempt_funnel({"waves": [{"batches": [
    {"brain": {"attemptDiagnostics": rows}},
]}], "acceptedProgramCompiledProviders": [], "acceptedRepairCount": 0})
assert funnel["generatedAttemptCount"] == 13, funnel
assert funnel["rejectedAttemptCount"] == 7, funnel
assert funnel["explorationOnlyAttemptCount"] == 6, funnel
assert funnel["withoutDispositionAttemptCount"] == 0, funnel
assert funnel["explorationOnlyProviders"] == sorted(f"probe-{i}" for i in range(7, 13))
assert funnel["compiledProgramCount"] == funnel["validatedRepairCount"] == 0, funnel
assert funnel["publicationAuthority"] is False
rows[-1]["repairSha256"] = "e" * 64
rows = [row for row in rows if not (
    row.get("provider") == "probe-12" and row.get("phase") == "exploration_progress"
    and row.get("repairSha256") == f"{13:064x}"
)]
undisposed = mod.brain_attempt_funnel({"waves": [{"batches": [
    {"brain": {"attemptDiagnostics": rows}},
]}]})
assert undisposed["generatedAttemptCount"] == 13
assert undisposed["explorationOnlyAttemptCount"] == 5
assert undisposed["withoutDispositionAttemptCount"] == 1
assert undisposed["withoutDispositionProviders"] == ["probe-12"]
assert undisposed["validatedRepairCount"] == 0

# A rejected no-streams child is a real executed negative only when its
# exact generated digest, profile, round and provider identify that candidate.
# Duplicates, wrong child hashes and unpinned legacy rejections cannot inflate
# the cryptographically attributable counter or confer media proof.
lineage = mod.brain_attempt_funnel({"waves": [{"batches": [{"brain": {
    "attemptDiagnostics": [
        {"provider": "sibling", "round": 2, "profile": "adaptive_runtime_recovery",
         "phase": "attempts", "status": "generated",
         "parentSha256": "c" * 64, "repairSha256": "d" * 64},
        {"provider": "sibling", "round": 2, "profile": "adaptive_runtime_recovery",
         "phase": "rejected", "status": "no_streams",
         "repairSha256": "d" * 64, "reasonCode": "required_category_playable_proof"},
        {"provider": "sibling", "round": 2, "profile": "adaptive_runtime_recovery",
         "phase": "rejected", "status": "no_streams",
         "repairSha256": "d" * 64, "reasonCode": "required_category_playable_proof"},
        {"provider": "sibling", "round": 2, "profile": "adaptive_runtime_recovery",
         "phase": "rejected", "status": "no_streams",
         "repairSha256": "e" * 64, "reasonCode": "safety_gate"},
        {"provider": "sibling", "round": 2, "profile": "adaptive_runtime_recovery",
         "phase": "rejected", "status": "no_streams", "reasonCode": "safety_gate"},
        {"provider": "sibling", "round": 3, "profile": "adaptive_runtime_recovery",
         "phase": "rejected", "status": "no_streams",
         "repairSha256": "d" * 64, "reasonCode": "safety_gate"},
    ],
}}]}], "acceptedRepairCount": 0})
assert lineage["generatedAttemptCount"] == 1, lineage
assert lineage["rejectedAttemptCount"] == 1, lineage
assert lineage["unattributedRejectedAttemptCount"] == 3, lineage
assert lineage["rejectedReasonCounts"] == {"required_category_playable_proof": 1}, lineage
assert lineage["generatedAndRejectedProviders"] == ["sibling"], lineage
assert lineage["validatedRepairCount"] == 0 and lineage["publicationAuthority"] is False
# The Deep raw audit must expose the exact retested child hash so the shared
# sanitizer can carry it to this funnel instead of inventing a linkage.
deep_source = ROOT / "scripts" / "deep_repair_loop.py"
if deep_source.is_file():
    deep_text = deep_source.read_text(encoding="utf-8")
    assert '"repair_sha256": str(candidate_variant.get("sha256") or "")' in deep_text


status = {
    "repairQueue": ["a", "b"],
    "providers": [
        {"provider": "a", "status": "ROUTE PROVEN"},
        {"provider": "b", "status": "CHAIN REACHED"},
        {"provider": "c", "status": "FULL OK"},
    ],
}
assert mod.selected_targets(status, set()) == ["a", "b"]
# Automatic Fast Repair selects ten nearest-to-proof providers, not the
# 12-provider queue and not the oldest repeated-failure WAF/continuation cases.
# Explicit caller-owned scope stays unchanged; no provider code is patched.
cohort_rows = [
    ("french-manga", "CANDIDATE OK", "provider_returned_streams", ["anime=playable_unverified/provider_returned_streams"]),
    ("papadustream", "REGRESSION PROVIDER JS", "provider_returned_streams, provider_network_zero_result", ["anime=playable_unverified/provider_returned_streams", "movie=no_streams", "tv=playable_unverified/provider_returned_streams"]),
    ("corsflix", "CHAIN REACHED", "provider_network_zero_result", []),
    ("nakios", "CHAIN REACHED", "provider_network_zero_result", []),
    ("primewire", "CHAIN REACHED", "provider_network_zero_result", []),
    ("anikototv", "ROUTE PROVEN", "provider_network_http_error", []),
    ("moiflix", "ROUTE PROVEN", "provider_network_http_error", []),
    ("anime-sama", "REGRESSION PROVIDER", "timeout", []),
    ("67movies", "NO PROOF", "provider_network_zero_result", []),
    ("frenchstream", "NO PROOF", "provider_network_zero_result", []),
    ("shuttletv", "NO PROOF", "provider_network_zero_result", []),
    ("french-anime", "NO PROOF", "provider_waf_challenge", []),
]
cohort_status = {
    "providers": [{"provider": provider, "status": state,
                   "dominantIssue": issue, "latestLaneVerdicts": verdicts}
                  for provider, state, issue, verdicts in cohort_rows],
    "repairQueue": [provider for provider, _, _, _ in cohort_rows],
}
eligible = mod.selected_targets(cohort_status, set())
chosen, postponed = mod.proof_first_cohort(cohort_status, eligible, limit=10)
assert len(chosen) == 10 and set(postponed) == {"shuttletv", "french-anime"}, (chosen, postponed)
assert chosen[:2] == ["french-manga", "papadustream"], chosen
# Among identical causal tiers, lower current-census difficulty goes first,
# never grants new Repair eligibility and retains explicit caller scope.
ordered_tie, deferred_tie = mod.proof_first_cohort(
    cohort_status, eligible, limit=10,
    difficulty={"primewire": 1, "nakios": 2, "corsflix": 3},
)
assert ordered_tie.index("primewire") < ordered_tie.index("nakios") < ordered_tie.index("corsflix")
assert set(ordered_tie) | set(deferred_tie) == set(eligible)

assert chosen[2:5] == ["corsflix", "nakios", "primewire"], chosen
assert chosen[5:7] == ["anikototv", "moiflix"], chosen
assert set(chosen) | set(postponed) == set(eligible)
assert mod.proof_first_cohort(cohort_status, eligible, limit=100)[0] == chosen
assert mod.proof_first_cohort(cohort_status, ["french-anime", "french-manga"], limit=10) == (
    ["french-manga", "french-anime"], []
)

# A completed zero-acceptance Fast attempt is Learning-owned until new source
# media appears. Automatic Fast rotates to different providers rather than
# consuming its ten slots on the same negative experiments. Explicit operator
# scope must remain independently retestable.
exhausted_status = {**cohort_status,
    "lastRepairAttempt": {
        "runId": "49367690653", "sourceCensusRunId": "49363655812",
        "acceptedRepairCount": 0, "candidateProviders": [], "validatedProviders": [],
        "selectedProviders": ["french-manga", "papadustream", "primewire", "67movies"],
        "deferredToLearningSlotProviders": ["french-manga", "papadustream", "primewire", "67movies"],
        "noProgressReason": "experiment_variants_exhausted",
    },
    "mediaEvidence": {"mediaPositiveFreshProviders": ["papadustream"]},
}
assert mod.exhausted_learning_debt(exhausted_status) == {"french-manga", "primewire", "67movies"}
auto_selected, auto_deferred = mod.proof_first_cohort(
    exhausted_status, eligible, avoid_exhausted=True,
)
assert len(auto_selected) == 9, (auto_selected, auto_deferred)
assert not {"french-manga", "primewire", "67movies"} & set(auto_selected)
assert "papadustream" in auto_selected
assert set(auto_selected) | set(auto_deferred) == set(eligible)
assert mod.proof_first_cohort(exhausted_status, eligible)[0] == chosen
for bad in (
    {"acceptedRepairCount": 1},
    {"candidateProviders": ["primewire"]},
    {"deferredToLearningSlotProviders": ["outsider"]},
    {"runId": "not-credible"},
):
    altered = {**exhausted_status, "lastRepairAttempt": {
        **exhausted_status["lastRepairAttempt"], **bad,
    }}
    assert mod.exhausted_learning_debt(altered) == set(), bad

assert mod.selected_targets(status, {"b"}) == ["b"]
assert mod.selected_targets(
    status, {"b", "c"}, allow_stale_requested=True
) == ["b"]
assert mod.selected_targets(
    status, {"c"}, allow_stale_requested=True
) == []
assert mod.dynamic_completeness_targets(status, {"dynamicVariantProviders":["c"]}) == {"c"}
safe_handoffs=mod.brain_learning_preferred_handoffs({
    "learningPreferredHandoffs":{
        "a":{
            "profile":"media_response_shape_inference_v1",
            "failureClass":"media_extraction_gap",
            "reason":"search_candidate_reached_successful_player_response_without_terminal_media",
            "sourceProfile":"search_contract_inference_v1",
            "deepestStage":"player",
            "providerRequestCount":12,
            "successfulPlayerResponseCount":5,
            "playerResponseKinds":["json","PRIVATE"],
            "successfulPlayerResponseDelta":5,
            "newPlayerResponseKinds":["json","PRIVATE"],
            "playerResponseFields":[
                "results:array","results[].servers[].embed:string","results[].token:string",
            ],
            "newPlayerResponseFields":[
                "results[].servers[].embed:string","results[].session:string",
            ],
        },
        "b":{
            "profile":"https://invalid.example",
            "failureClass":"media_extraction_gap",
            "reason":"search_candidate_reached_successful_player_response_without_terminal_media",
        },
    }
},{"a","b"})
assert set(safe_handoffs)=={"a"},safe_handoffs
assert safe_handoffs["a"]["publicationAuthority"] is False
assert safe_handoffs["a"]["successfulPlayerResponseCount"]==5,safe_handoffs
assert safe_handoffs["a"]["playerResponseKinds"]==["json"],safe_handoffs
assert safe_handoffs["a"]["newPlayerResponseKinds"]==["json"],safe_handoffs
assert safe_handoffs["a"]["playerResponseFields"]==[
    "results:array","results[].servers[].embed:string",
],safe_handoffs
assert safe_handoffs["a"]["newPlayerResponseFields"]==[
    "results[].servers[].embed:string",
],safe_handoffs
script_handoffs=mod.brain_learning_preferred_handoffs({
    "learningPreferredHandoffs":{
        "script-case":{
            "profile":"external_player_script_request_bootstrap_v1",
            "failureClass":"media_extraction_gap",
            "reason":"player_html_has_unfetched_same_origin_script_resources",
            "sourceProfile":"adaptive_runtime_recovery",
            "deepestStage":"player",
            "providerRequestCount":292,
            "successfulProviderRequestCount":288,
            "successfulPlayerResponseCount":80,
            "playerScriptResourceCount":70,
            "playerScriptResourceDelta":70,
            "externalScriptBootstrapRequestCount":0,
            "playerContinuationRequestCount":0,
            "playerScriptResourceOrigins":["same_origin","cross_origin","https://secret.invalid"],
            "requestUrl":"https://private.invalid/?token=NOT_SAFE",
            "headers":{"cookie":"NOT_SAFE"},
            "proofAuthority":True,
        },
        "continuation-case":{
            "profile":"player_response_continuation_v1",
            "failureClass":"media_extraction_gap",
            "reason":"external_player_script_http_2xx_without_executed_continuation",
            "sourceProfile":"external_player_script_request_bootstrap_v1",
            "externalScriptBootstrapTwoXxCount":3,
            "playerContinuationRequestCount":0,
        },
        "wrong-reason":{
            "profile":"external_player_script_request_bootstrap_v1",
            "failureClass":"media_extraction_gap",
            "reason":"https://private.invalid",
        },
    }
}, {"script-case","continuation-case","wrong-reason"})
assert set(script_handoffs)=={"script-case","continuation-case"},script_handoffs
assert script_handoffs["script-case"]["playerScriptResourceCount"]==70
assert script_handoffs["script-case"]["playerScriptResourceOrigins"]==["cross_origin","same_origin"]
assert script_handoffs["script-case"]["proofAuthority"] is False
assert script_handoffs["script-case"]["publicationAuthority"] is False
assert script_handoffs["continuation-case"]["externalScriptBootstrapTwoXxCount"]==3
assert "private.invalid" not in json.dumps(script_handoffs)
assert "NOT_SAFE" not in json.dumps(script_handoffs)

sample_brain={"waves":[{"batches":[{"brain":{"attemptDiagnostics":[
    {"provider":"frenchstream","phase":"attempts","status":"generated",
     "parentSha256":"a"*64},
    {"provider":"frenchstream","phase":"attempts","status":"generated",
     "parentSha256":"b"*64},
    {"provider":"corsflix","phase":"exploration_progress","status":"",
     "parentSha256":"c"*64},
    {"provider":"primewire","phase":"attempts","status":"generated",
     "parentSha256":"https://private.invalid"},
]}}]}]}
assert mod.brain_initial_parent_sha256(
    sample_brain,{"frenchstream","corsflix","primewire"}
)=={"frenchstream":"a"*64}
assert mod.brain_initial_parent_sha256({},{"frenchstream"})=={}
assert mod.selected_targets(
    status, {"c"}, architecture_force=True, completeness={"c"}
) == ["c"]
try:
    mod.selected_targets(status, {"c"})
except ValueError:
    pass
else:
    raise AssertionError("explicit non-repair provider must fail closed")
try:
    mod.selected_targets(status, {"d"}, architecture_force=True, completeness={"c"})
except ValueError:
    pass
else:
    raise AssertionError("FORCE must fail closed outside current dynamic completeness debt")

source = SCRIPT.read_text(encoding="utf-8")
for required in (
    "run_provider_brain_repair.py",
    "run_provider_retest.py",
    "acceptedProgramCompiledProviders",
    "fixedInLabProviders",
    "--max-rounds-per-batch",
    "--strict-wave-cap",
    "default=1",
    "--architecture-force",
    "dynamicVariantProviders",
    "FIELD_PROVIDER_FAST_REPAIR_STALE_TARGETS",
):
    assert required in source, required
for forbidden in (
    "materialize_provider_v3_all.py",
    "recover_provider_routes_from_upstreams.py",
    "merge_waf_census_transport.py",
    "provider-waf-browser-session",
):
    assert forbidden not in source, forbidden


workflow = (ROOT / ".github/workflows/provider-fast-repair.yml").read_text(encoding="utf-8")
# The previous Fast #49675453121 was limited to one wave, although four
# generated exact-byte children progressed and two had a player-script causal
# successor. With a one-wave default, that successor cannot execute. Keep a
# strict explicit one-wave opt-in, but default to two *within the same budget*.
assert 'description: Brain waves; default two permits one causal successor wave' in workflow
assert 'default: "2"' in workflow.split("      waves:", 1)[1].split("      time_budget_seconds:", 1)[0]
assert workflow.count("DISPATCH_WAVES: ${{ inputs.waves || '2' }}") == 2
assert 'waves="${DISPATCH_WAVES:-2}"' in workflow
assert "requeue_waves=\"${{ inputs.waves || '2' }}\"" in workflow
# Caller-supplied (or trigger-supplied) explicit waves=1 must stay valid.
assert 'options: ["1", "2", "3", "4", "5", "6"]' in workflow
assert 'print(str(int(d.get(\'waves\') or 3)))' in workflow
for required in (
    "Persist current unresolved Fast Brain debt into LEARN handoff",
    "scripts/provider_repair_learn_handoff_v1.py",
    "automation/provider-repair-learn-handoff-v1.json",
    "learnHandoffProviders",
    "FIELD_PROVIDER_FAST_REPAIR_LEARNING_DEBT",
    "owner=parallel-family-learning",
    "dispatch_learning_family_cohorts.sh",
    "MAX_COHORTS=8",
    "Import sanitized persistent Learning and Brain LLM priors",
    "scripts/import_external_brain_llm_guidance.py",
    "NiakVIO-Brain-LLM.git",
    "NIAKVIO_BRAIN_LLM_GUIDANCE=",
    "FIELD_PROVIDER_FAST_REPAIR_EXTERNAL_LLM_GUIDANCE",
    "scripts/resolve_validated_brain_pin.py",
    "--brain-llm-sha",
    "--negative-memory automation/brain-repair-memory.json",
    "empty-after-negative-memory-filter",
    "max_rounds_per_batch",
    "maxRoundsPerBatch",
    "FIELD_PROVIDER_FAST_REPAIR_REQUEUE",
    "brain_llm_advisor_execution_test.py",
    'options: ["1", "2", "3", "4", "5", "6"]',
    "remote-main-trigger",
    "source_trigger_blob",
    "remote_trigger_blob",
    "provider-fast-repair-current-trigger.json",
    'git show "origin/main:.github/triggers/provider-fast-repair.json"',
    "requeue_target_providers",
    "-f target_providers=\"$requeue_target_providers\"",
    "-f waves=\"$requeue_waves\"",
    '-f time_budget_seconds="$(python3 scripts/normalize_fast_repair_dispatch_budget.py "$requeue_budget")"',
    "-f max_rounds_per_batch=\"$requeue_rounds\"",
):
    assert required in workflow, required
# Evidence-only workflow/census history must not restart the exact same
# 0-accepted Fast cohort. Changed Brain memory, executable sources, target
# trigger, semantic provider status or bounded causal evidence must authorize
# a retry even when the top-level status string remains unchanged.
assert "FIELD_PROVIDER_FAST_REPAIR_REQUEUE skipped=no_executable_or_causal_evidence_drift" in workflow
assert 'git merge-base --is-ancestor "$GITHUB_SHA" "$remote_main"' in workflow
assert 'git diff --quiet "$GITHUB_SHA" "$remote_main" --' in workflow
assert "automation/brain-repair-memory.json" in workflow
assert '--negative-memory "$RUNNER_TEMP/brain-learning-fast-repair.json"' in workflow
assert "automation/brain-positive-program-memory.json" in workflow
assert "automation/provider-repair-candidate-evidence.json" in workflow
assert "automation/provider-repair-batch-refined-latest.json" in workflow
assert "automation/provider-targeted-regression-recovery-latest.json" in workflow
assert "automation/provider-census-status.json" in workflow
for causal_field in (
    "latestLaneVerdicts",
    "evidenceDepth",
    "harnessTransportClass",
    "brainCheckRequired",
    "repairEligible",
    "authorityAction",
    "authorityClass",
    "targetedTransportClass",
    "targetedTransportEvidence",
):
    assert causal_field in workflow, causal_field
assert "causal_census_jq=" in workflow
scope_script=(ROOT/"scripts/fast_repair_target_scope.sh").read_text(encoding="utf-8")
assert "causal_plan_jq=" in scope_script
assert "causal_handoff_jq=" in scope_script
assert 'old_census" = "$new_census"' in workflow
assert 'old_plan" == "$new_plan"' in scope_script
assert 'old_handoff" == "$new_handoff"' in scope_script
assert "FIELD_PROVIDER_FAST_REPAIR_STALE_TARGET_SCOPE" in scope_script
assert "fast_repair_target_scope_stable" in scope_script
assert "map(del(.dynamicVariantTargetProviders))" in (ROOT / "scripts/early_fast_repair_preflight.sh").read_text(encoding="utf-8")
assert "map(del(.dynamicVariantTargetProviders))" in scope_script
assert 'source_ref:automation/provider-repair-batch-plan-latest.json' in scope_script
assert 'remote_ref:automation/provider-repair-learn-handoff-v1.json' in scope_script
assert ".github/triggers/provider-fast-repair.json; then" in workflow
assert workflow.index("skipped=no_executable_or_causal_evidence_drift") < workflow.index("requeue_target_provider=")
# Never allow a workflow_run event to re-trigger a zero-progress Fast Repair.
# The workflow may legitimately query .workflow_runs[] to avoid overlapping
# native TV sessions; only an actual event trigger would create this loop.
trigger_section = workflow.split("\non:\n", 1)[1].split("\npermissions:\n", 1)[0]
assert "workflow_run:" not in trigger_section
assert "workflow_dispatch:" in trigger_section
assert "\n  push:\n" in trigger_section
assert '.workflow_runs[]' in workflow
# Both queued and in-progress native tests reserve the official-TV lab.
# Ignoring queued runs would race concurrent proof-only Fast cohorts.
assert 'for native_status in in_progress queued; do' in workflow
assert 'status=$native_status&per_page=100' in workflow
assert 'reason=native-run-inventory-unavailable' in workflow
assert 'reason=native-run-inventory-invalid' in workflow
early = (ROOT / "scripts/early_fast_repair_preflight.sh").read_text(encoding="utf-8")
# The native fixture sampler is an independent official-client diagnostic,
# not an executable Brain Repair source. Its own native run is source-pinned.
# A native-only sampling edit must not discard a completed zero-accepted Fast
# portfolio run or manufacture a new repair experiment.
neutral_native_path = ":(exclude)scripts/run_native_corpus_tv_suite.sh"
assert neutral_native_path in early, "preflight must ignore native-only fixture sampling"
assert neutral_native_path in workflow, "late Fast requeue must agree with preflight"
# The Android TV guest-session fix changes only generated androidTest/ADB
# observability, never the Repair Brain or any published provider JS.
# An unrelated 0-accepted Fast run must not dispatch the same eight providers.
for native_only in (
    "scripts/augment_native_corpus_request_contract.py",
    "scripts/native_player_diagnostics_codegen.py",
    "scripts/drain_native_frontend_phase.sh",
    "scripts/capture_native_device_frontend.sh",
    "scripts/watch_native_device_frontend.sh",
):
    native_exclusion=f"':(exclude){native_only}'"
    assert native_exclusion in early, ("early-native-only", native_only)
    assert native_exclusion in workflow, ("late-native-only", native_only)
assert "engine_v2 providers provider-bases provider-overrides.json" in workflow, (
    "Fast must still requeue executable Brain/provider bytes"
)
assert "scripts" in early and "engine_v2" in early
assert "scripts " in workflow and "engine_v2 providers" in workflow

# Learning dispatch-only edits must not requeue an expensive, unchanged
# provider Repair. The old stale exit also dropped its Learning handoff.
for dispatch_only in (
    "scripts/provider_learning_dispatch_gate.py",
    # Learning Qwen gap completion is never imported by the Fast Brain runner.
    "scripts/fill_brain_learning_guidance_gaps.py",
    "scripts/plan_learning_family_dispatch.py",
    "scripts/dispatch_learning_family_cohorts.sh",
):
    assert f"':(exclude){dispatch_only}'" in early, dispatch_only
    assert f"':(exclude){dispatch_only}'" in workflow, dispatch_only
handoff_marker = (
    'if [ -n "$causal_targets" ] && [ -n "$old_census" ] '
    '&& [ "$old_census" = "$new_census" ] &&'
)
assert 'source scripts/fast_repair_target_scope.sh "$GITHUB_SHA" "$remote_main" "$causal_targets"' in workflow
assert "scripts/fast_repair_target_scope.sh" in workflow
assert workflow.count(handoff_marker) == 1, "stale Fast gate must be scoped"
handoff_gate = workflow.split(handoff_marker, 1)[1]
assert handoff_gate.index("record_learning_debt") < handoff_gate.index("exit 0")
assert handoff_gate.index("learning_handoff_attempted=true") < handoff_gate.index("exit 0")
assert 'git show "$remote_main:scripts/provider_learning_dispatch_gate.py"' in handoff_gate

# The post-run census comparator must not include unrelated providers.
# Exercise its exact jq expression when jq is available on the test host.
import shutil
import subprocess
import re
assert "causal_targets" in workflow and "selectedProviders" in workflow
assert 'jq -c --arg scope "$causal_targets" "$causal_census_jq"' in workflow
if shutil.which("jq"):
    match = re.search(r"causal_census_jq='([^']+)'", workflow)
    assert match, "missing scoped causal census filter"
    example = {"repairQueue": ["first", "other"], "providers": [
        {"provider": "first", "status": "NO PROOF", "evidenceDepth": ["movie=player"]},
        {"provider": "other", "status": "FULL OK", "evidenceDepth": ["anime=media"]},
    ]}
    def census_scope(payload):
        proc = subprocess.run(
            ["jq", "-c", "--arg", "scope", "first", match.group(1)],
            input=json.dumps(payload), text=True, capture_output=True, check=True,
        )
        return json.loads(proc.stdout)
    baseline = census_scope(example)
    assert baseline["repairQueue"] == ["first"]
    assert [row["provider"] for row in baseline["providers"]] == ["first"]
    unrelated_change = json.loads(json.dumps(example))
    unrelated_change["providers"][1]["status"] = "NO PROOF"
    unrelated_change["repairQueue"].append("another")
    assert census_scope(unrelated_change) == baseline
    selected_change = json.loads(json.dumps(example))
    selected_change["providers"][0]["evidenceDepth"] = ["movie=player,script"]
    assert census_scope(selected_change) != baseline

    # A Census refresh that changes all non-target family and handoff rows
    # must not spin the same 3-wave Fast again. Actual selected source-owned
    # family/strategy changes still require a new executable replay.
    from copy import deepcopy
    plan_match = re.search(r"causal_plan_jq='([^']+)'", scope_script)
    handoff_match = re.search(r"causal_handoff_jq='([^']+)'", scope_script)
    # Read the exact early-preflight jq program without fragile shell quoting.
    early_marker = 'jq -c --arg csv "$early_targets" ' + "'"
    assert early_marker in early
    early_jq = early.split(early_marker, 1)[1].split("' 2>/dev/null", 1)[0]
    assert plan_match and handoff_match and early_jq.strip()
    assert " ".join(plan_match.group(1).split()) == " ".join(early_jq.split()), (
        "late target-plan comparator must match the early preflight"
    )
    plan_data={"sourceRunId":"older","groups":[{
        "groupId":"terminal-extraction","repairScope":"terminal-extraction",
        "capabilityStrategy":"mixed_embed_resolver",
        "runtimeFamilySignature":"mixed_embed_resolver",
        "causalIssueSignature":"network_zero_result",
        "evidenceDepthSignature":"chain","transportSignature":"not-applicable",
        "selectionAuthorities":["provider-census-status.json:brainCheckRequired"],
        "providers":["corsflix","primewire","unrelated"],
        "dynamicVariantProviders":["unrelated"],"providerCount":3,
    }]}
    def family_scope(value):
        p=subprocess.run(["jq","-c","--arg","csv","corsflix,primewire",plan_match.group(1)],
                         input=json.dumps(value),capture_output=True,text=True,check=True)
        return json.loads(p.stdout)
    baseline_plan=family_scope(plan_data)
    assert len(baseline_plan)==1
    refreshed=deepcopy(plan_data)
    refreshed["sourceRunId"]="newer"
    refreshed["groups"][0]["providerCount"]=50
    refreshed["groups"][0]["providers"].append("another-unrelated")
    refreshed["groups"][0]["dynamicVariantProviders"].append("another-unrelated")
    refreshed["groups"].append({"groupId":"unrelated-census","providers":["some-other"]})
    assert family_scope(refreshed)==baseline_plan
    # Real WAF/Census overlay 49381696712 changed Papadustream's
    # dynamicVariantProviders without changing its terminal extraction
    # signature or current fixture media. This is coverage/LEARN debt,
    # not authority to requeue an unchanged 0-candidate Fast trial.
    selected_variant_only=deepcopy(refreshed)
    selected_variant_only["groups"][0]["dynamicVariantProviders"].append("primewire")
    assert family_scope(selected_variant_only)==baseline_plan
    changed=deepcopy(refreshed)
    changed["groups"][0]["causalIssueSignature"]="new_provider_cause"
    assert family_scope(changed)!=baseline_plan
    changed=deepcopy(refreshed)
    changed["groups"][0]["providers"].remove("primewire")
    assert family_scope(changed)!=baseline_plan
    def handoff_scope(value):
        p=subprocess.run(["jq","-cS","--arg","scope","corsflix,primewire",
                          handoff_match.group(1)],
                         input=json.dumps(value),capture_output=True,text=True,check=True)
        return json.loads(p.stdout)
    a={"providers":{"corsflix":{"owner":"LEARN","profile":"player_v1"},
                    "primewire":{"owner":"LEARN","profile":"media_v2"},
                    "unrelated":{"owner":"LEARN","profile":"noise"}}}
    baseline_handoff=handoff_scope(a)
    b=deepcopy(a)
    b["providers"]["unrelated"]["profile"]="new-unrelated"
    b["providers"]["some-other"]={"owner":"LEARN"}
    assert handoff_scope(b)==baseline_handoff
    b["providers"]["primewire"]["profile"]="changed-target"
    assert handoff_scope(b)!=baseline_handoff
    assert handoff_scope({"providers":{}})!=(baseline_handoff)

assert "FIELD_PROVIDER_FAST_REPAIR_EARLY_REQUEUE" in early
assert "FIELD_PROVIDER_FAST_REPAIR_EARLY_CANCEL" in early
assert 'gh workflow run provider-fast-repair.yml' in early
assert 'gh run cancel "$GITHUB_RUN_ID"' in early
assert 'prior_fast_run_id="${DISPATCH_PRIOR_FAST_RUN_ID:-}"' in early
assert 'args+=(-f prior_fast_run_id="$prior_fast_run_id")' in early
assert 'DISPATCH_PRIOR_FAST_RUN_ID: ${{ inputs.prior_fast_run_id || \'\' }}' in workflow
assert 'git diff --quiet "$GITHUB_SHA" "$remote_main"' in early
assert 'base_executable_stable=false' in early
assert 'causal_plan_slice()' in early
assert 'FIELD_PROVIDER_FAST_REPAIR_EARLY_CAUSAL_PLAN' in early
assert 'authority=target-family-slice' in early
assert 'automation/provider-repair-batch-plan-latest.json' in early
assert 'runtimeFamilySignature' in early and 'causalIssueSignature' in early and 'evidenceDepthSignature' in early
assert 'dynamicVariantTargetProviders' in early
assert 'if [ -n "$early_targets" ]; then' in early
assert 'old_plan_slice" = "$new_plan_slice"' in early
assert ".github/workflows/provider-fast-repair.yml" in early
assert workflow.index("Requeue stale executable source before expensive Repair") < workflow.index("Install locked Node tooling")
assert workflow.index("Requeue stale executable source before expensive Repair") < workflow.index("Run provider-local Brain Repair")
dispatcher = (ROOT / "scripts/dispatch_learning_family_cohorts.sh").read_text(encoding="utf-8")
assert "plan_learning_family_dispatch.py" in dispatcher
assert "MAX_COHORTS" in dispatcher
assert "FIELD_PROVIDER_FAST_REPAIR_LEARNING_PARALLEL" in dispatcher
assert "target_providers=\"$cohort_filter\"" in dispatcher
assert "dispatch_learning_family_cohorts.sh" in workflow
assert "MAX_COHORTS=8" in workflow
assert 'LEARNING_SELECTION="${selection:-}"' in workflow
assert "brain-learning/proposals:engine_v2/learning/dispatch-ledger.json" in workflow
assert "FIELD_PROVIDER_FAST_REPAIR_DISPATCH_LEDGER source=brain-learning/proposals" in workflow
assert "main-migration-fallback" in workflow
# A stale result has only negative experiment-memory authority. Requeued runs
# can import it solely from a same-repo, same-workflow, unchanged runtime and
# provider byte lineage; this never imports or publishes stale provider bytes.
assert "prior_fast_run_id" in workflow
assert 'prior_fast_run_id="$GITHUB_RUN_ID"' in workflow
assert "Restore compatible stale Fast Brain negative priors" in workflow
assert 'git merge-base --is-ancestor "$prior_sha" "$GITHUB_SHA"' in workflow
assert 'git diff --quiet "$prior_sha" "$GITHUB_SHA"' in workflow
assert "merge_stale_fast_repair_memory.py" in workflow
# Stale no-progress runs may pass negative priors to the next run if the
# published provider bundles did not change, even when unpublished common
# ProviderBase generator source changes (e.g. the V28 native capability gate).
# All other script/core and published-byte differences still block the import.
assert "':(exclude)scripts/provider_base_store.py'" in workflow
assert 'providers provider-bases provider-v3-materialization.json' in workflow
assert 'provider-overrides.json engine_v2 provider-v3-quick-yield.json' in workflow
assert 'scripts \' :(exclude)' not in workflow
assert "executable-or-provider-byte-drift" in workflow
assert "provider-fast-repair-$prior" in workflow
fast_artifact_block = workflow.split("name: provider-fast-repair-${{ github.run_id }}",1)[1].split("retention-days:",1)[0]
assert "automation/brain-repair-memory.json" in fast_artifact_block
assert "\n            providers/\n" not in fast_artifact_block
assert "\n            provider-bases/\n" not in fast_artifact_block

assert "arm_learning_trigger" not in workflow
assert "cat > .github/triggers/brain-learning-reconstruction" not in workflow
assert "provider_learning_dispatch_gate.py mark" not in workflow
# A strict wave cap now produces a durable unvisited sibling debt. Real
# continuation is a separate, bounded Fast run, never a trusted fanout or a
# mutation/validation shortcut. The sole source of allowed targets is the
# exact-cohort deterministic resume selector; skip on main drift or pending
# Fast work, and dispatch after evidence is committed.
resume_block = workflow.split("dispatch_unvisited_siblings() {", 1)[1].split(
    "\n          }", 1,
)[0]
assert "select_provider_repair_resume_scope.py" in resume_block
assert 'if [ "$publication_allowed" = "true" ]; then' in resume_block
assert 'if [ "${#next_targets[@]}" -gt 12 ]; then' in resume_block
assert 'if [ "$(git rev-parse origin/main)" != "$(git rev-parse HEAD)" ]; then' in resume_block
assert "for state in queued pending requested; do" in resume_block
assert "reason=other-fast-run-queued" in resume_block
assert 'target_providers="$next_csv"' in resume_block
assert "-f waves=2 -f time_budget_seconds=1200" in resume_block
assert "-f max_rounds_per_batch=2 -f publish_validated=true" in resume_block
assert "-f architecture_force=false -f prior_fast_run_id" in resume_block
assert workflow.count("dispatch_unvisited_siblings\n            record_learning_debt") == 2

assert "group: provider-fast-repair-main" in workflow
assert "cancel-in-progress: false" in workflow
assert "cancel-in-progress: true" not in workflow

assert workflow.count('force_mode="${{ inputs.architecture_force || false }}"') == 2
assert workflow.count("force_mode=\"$(jq -r '.architectureForce == true' .github/triggers/provider-fast-repair.json)\"") == 2
assert 'architecture_force:' in workflow
assert 'Path(".github/triggers/provider-brain-autopilot.json")' not in workflow
assert 'stalled=str(summary.get("brainNoProgressReason")' not in workflow
assert '-f architecture_force="$requeue_force"' in workflow
assert "print('true' if d.get('architectureForce') is True else 'false')" in workflow
assert 'publish_proposal="false"' in workflow
assert 'PUBLISH_PROPOSAL="$publish_proposal"' in workflow
assert '-f publish_proposal="$PUBLISH_PROPOSAL"' in dispatcher
assert 'args+=(-f architecture_force=true)' in dispatcher
assert 'architecture_force=$force_mode' in workflow
assert 'publish_proposal=$publish_proposal' in workflow

validated_publish_block = workflow.split(
    'if [ "$publish" = "true" ] && [ "$publication_allowed" = "true" ]; then',
    1,
)[1].split("else", 1)[0]
for publication_file in (
    "manifest.json",
    "vf/manifest.json",
    "no-anime/manifest.json",
    "vf-no-anime/manifest.json",
    "provider_catalog.json",
    "PROVENANCE.json",
    "provider-v3-materialization.json",
):
    assert publication_file in validated_publish_block, publication_file

# Execute the actual bounded follow-up shell function with isolated fake git
# and gh commands. A source comment or string assertion alone would not prove
# this pipeline really dispatches the remaining providers without touching
# production. All fixtures and command logs stay in a temp directory.
import os
import subprocess
import tempfile
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    executable = work / "bin"
    executable.mkdir()
    git_mock = executable / "git"
    git_mock.write_text(
        "#!/bin/sh\n"
        "case \"$1\" in\n"
        "  fetch) exit 0 ;;\n"
        "  rev-parse) case \"$2\" in\n"
        "    origin/main) printf '%s\\n' \"$FAKE_ORIGIN\" ;;\n"
        "    HEAD) printf '%s\\n' \"$FAKE_HEAD\" ;;\n"
        "    *) exit 2 ;;\n"
        "  esac ;;\n"
        "  *) exit 2 ;;\n"
        "esac\n",
        encoding="utf-8",
    )
    git_mock.chmod(0o755)
    gh_mock = executable / "gh"
    gh_mock.write_text(
        "#!/bin/sh\n"
        "if [ \"$1\" = api ]; then printf '%s\\n' \"$FAKE_QUEUE_COUNT\"; exit 0; fi\n"
        "if [ \"$1\" = workflow ] && [ \"$2\" = run ]; then\n"
        "  printf '%s\\n' \"$*\" >>\"$FAKE_DISPATCH_LOG\"; exit 0\n"
        "fi\n"
        "exit 2\n",
        encoding="utf-8",
    )
    gh_mock.chmod(0o755)

    resume_fn = "dispatch_unvisited_siblings() {" + resume_block + "\n          }\n"
    resume_fn = resume_fn.replace(
        "resume_report=automation/provider-brain-repair-latest.json",
        'resume_report="$FAKE_REPORT"',
    ).replace(
        "resume_status=automation/provider-census-status.json",
        'resume_status="$FAKE_STATUS"',
    )
    saved_status = {
        "repairQueue": ["visited", "untested"],
        "lastRepairAttempt": {
            "selectedProviders": ["visited", "untested"],
            "sourceCensusRunId": "census-1",
            "timeBudgetExhausted": False,
            "noProgressReason": "unvisited_provider_wave_cap",
        },
    }
    saved_report = {
        "selectedProviders": ["visited", "untested"],
        "processedProviders": ["visited"],
        "unvisitedProviders": ["untested"],
        "sourceCensusRunId": "census-1",
        "strictWaveCap": True,
        "requestedWaves": 2,
        "effectiveWaves": 2,
        "timeBudgetExhausted": False,
        "noProgressReason": "unvisited_provider_wave_cap",
        "resumeRecommended": True,
    }
    status_path, report_path, dispatch_log = (
        work / "status.json", work / "report.json", work / "dispatch.log"
    )
    def run_followup(
        status_value=saved_status, report_value=saved_report, *,
        publication=False, pending="0", origin="current",
    ):
        status_path.write_text(json.dumps(status_value), encoding="utf-8")
        report_path.write_text(json.dumps(report_value), encoding="utf-8")
        dispatch_log.unlink(missing_ok=True)
        env = {
            **os.environ,
            "PATH": f"{executable}{os.pathsep}{os.environ.get('PATH', '')}",
            "FAKE_STATUS": str(status_path),
            "FAKE_REPORT": str(report_path),
            "FAKE_DISPATCH_LOG": str(dispatch_log),
            "FAKE_QUEUE_COUNT": pending,
            "FAKE_ORIGIN": origin,
            "FAKE_HEAD": "current",
            "GITHUB_REPOSITORY": "niakw/NiakVIO",
            "GITHUB_RUN_ID": "42",
        }
        run = subprocess.run(
            ["bash", "-c", resume_fn +
             f"\npublication_allowed={'true' if publication else 'false'}\n"
             "dispatch_unvisited_siblings\n"],
            cwd=ROOT, env=env, capture_output=True, text=True, timeout=20,
        )
        assert run.returncode == 0, (run.stdout, run.stderr)
        return run.stdout, dispatch_log.read_text(encoding="utf-8") if dispatch_log.exists() else ""

    output, issued = run_followup()
    assert "dispatched=true count=1 providers=untested" in output, output
    assert "-f target_providers=untested" in issued, issued
    assert "-f prior_fast_run_id=42" in issued, issued
    assert "-f architecture_force=false" in issued, issued
    assert "-f waves=2" in issued and "-f time_budget_seconds=1200" in issued, issued
    for changes in (
        {"publication": True},
        {"pending": "1"},
        {"pending": "not-an-integer"},
        {"origin": "stale-head"},
        {"report_value": {**saved_report, "strictWaveCap": False}},
        {"report_value": {**saved_report, "noProgressReason": "experiment_variants_exhausted"}},
        {"report_value": {**saved_report, "unvisitedProviders": ["visited"]}},
        {"report_value": {**saved_report, "resumeRecommended": False}},
        {"status_value": {**saved_status, "repairQueue": ["visited"]}},
        {"status_value": {**saved_status, "lastRepairAttempt": {
            **saved_status["lastRepairAttempt"], "sourceCensusRunId": "stale-census",
        }}},
    ):
        output, issued = run_followup(**changes)
        assert not issued and "dispatched=true" not in output, (changes, output, issued)

# Real #49402694021: GitHub workflow_dispatch rejected 1000 seconds on stale
# handoff; normalization must inspect its exact allowed choices and never
# increase operator budget or replay from native-only instrumentation drift.
BUDGET_NORMALIZER = ROOT / "scripts/normalize_fast_repair_dispatch_budget.py"
for raw, wanted in (("600","600"),("900","900"),("1000","900"),
                    ("1200","1200"),("1600","1200"),("1800","1800"),("2400","2400")):
    p=subprocess.run(["python3",str(BUDGET_NORMALIZER),raw],
                     cwd=ROOT,capture_output=True,text=True,timeout=5)
    assert p.returncode==0 and p.stdout.strip()==wanted, (raw,p.stdout,p.stderr)
for raw in ("0","599","-1","bad","99999"):
    p=subprocess.run(["python3",str(BUDGET_NORMALIZER),raw],
                     cwd=ROOT,capture_output=True,text=True,timeout=5)
    assert p.returncode!=0, raw
assert "normalize_fast_repair_dispatch_budget.py" in early
# The durable Fast workflow remains on its previously accepted YAML structure.
# Stale *preflight* handles budget normalization and skips native-only drift;
# any late unaccepted dispatch stays red, never a fake persisted repair.
assert "normalize_fast_repair_dispatch_budget.py" in early
assert "args=(gh workflow run provider-fast-repair.yml" in workflow
for rel in (
    "scripts/native_player_diagnostics_codegen.py",
    "scripts/drain_native_frontend_phase.sh",
    "scripts/capture_native_device_frontend.sh",
    "scripts/watch_native_device_frontend.sh",
):
    pathspec=f"':(exclude){rel}'"
    assert pathspec in early, rel

print("provider fast repair separation contract passed")
