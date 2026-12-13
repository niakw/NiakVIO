#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "provider_learning_dispatch_gate.py"
spec = importlib.util.spec_from_file_location("dispatch_gate", SCRIPT)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def brain(signature="sig-a", profile="chain_terminal_extractor_v1", harness=None):
    return {
        "deferredLearningProviders": ["demo", "harness"],
        "harnessDifferentialProviders": list(harness or []),
        "waves": [{
            "batches": [{
                "brain": {
                    "plans": {
                        "demo-key": {
                            "providerId": "demo",
                            "failureClass": "chain_terminal_gap",
                            "signature": signature,
                            "repairScope": "provider",
                            "repairType": "targeted_runtime",
                            "learningDisposition": "invent-new-strategy",
                            "allowedProfiles": [profile],
                            "experimentVariant": 4,
                            "experimentGeneration": 2,
                            "llmAdvisorStrategy": "",
                            "llmAdvisorProfile": "",
                            "llmAdvisorExperimentFingerprint": "",
                        },
                        "harness-key": {
                            "providerId": "harness",
                            "failureClass": "route_proven_gap",
                            "signature": "harness-sig",
                            "repairScope": "harness-compatibility",
                            "repairType": "harness_differential",
                            "learningDisposition": "harness-fix-required-before-provider-learning",
                            "allowedProfiles": [],
                        },
                    }
                }
            }]
        }],
    }


first = module.select(brain(harness=["harness"]), {"providers": {}}, ["demo", "harness"])
assert first["eligibleProviders"] == ["demo"], first
assert first["harnessDifferentialExcludedProviders"] == ["harness"], first
fp = first["eligible"][0]["fingerprint"]
assert len(fp) == 64

ledger = module.mark_dispatched(
    {"schemaVersion": 1, "providers": {}},
    first,
    repair_run_id="repair-1",
    learning_run_id="learn-1",
)
assert ledger["providers"]["demo"]["lastDispatchedFingerprint"] == fp
assert ledger["providers"]["demo"]["dispatchCount"] == 1

# Replaying a successful mark must not inflate dispatchCount or replace the
# original dispatch provenance; this also covers at-least-once job retries.
replayed_mark = module.mark_dispatched(
    ledger,
    first,
    repair_run_id="repair-retry",
    learning_run_id="learn-retry",
)
assert replayed_mark == ledger, replayed_mark

repeat = module.select(brain(harness=["harness"]), ledger, ["demo", "harness"])
assert repeat["eligibleProviders"] == [], repeat
assert repeat["suppressedRepeatProviders"] == ["demo"], repeat

changed = module.select(brain(signature="sig-b", harness=["harness"]), ledger, ["demo"])
assert changed["eligibleProviders"] == ["demo"], changed
assert changed["eligible"][0]["fingerprint"] != fp

# Retry bookkeeping alone cannot re-authorize a previously dispatched method.
# A new generation/variant is not a new causal strategy.
ordinal_only = brain(harness=["harness"])
ordinal_plan = ordinal_only["waves"][0]["batches"][0]["brain"]["plans"]["demo-key"]
ordinal_plan["experimentVariant"] = 200
ordinal_plan["experimentGeneration"] = 300
assert module.plan_fingerprint("demo", ordinal_plan) == fp
ordinal_repeat = module.select(ordinal_only, ledger, ["demo"])
assert ordinal_repeat["eligibleProviders"] == [], ordinal_repeat
assert ordinal_repeat["suppressedRepeatProviders"] == ["demo"], ordinal_repeat

# Removing the counters also preserves causal identity for older plan schemas.
ordinal_plan.pop("experimentVariant")
ordinal_plan.pop("experimentGeneration")
assert module.plan_fingerprint("demo", ordinal_plan) == fp

changed_method = module.select(
    brain(profile="player_media_extractor_v1", harness=["harness"]),
    ledger,
    ["demo"],
)
assert changed_method["eligibleProviders"] == ["demo"], changed_method
assert changed_method["eligible"][0]["fingerprint"] != fp

# History, not only the last value, owns anti-replay. A -> B -> A must not
# auto-dispatch A again.
ledger_b = module.mark_dispatched(
    ledger,
    changed_method,
    repair_run_id="repair-2",
    learning_run_id="learn-2",
)
assert len(ledger_b["providers"]["demo"]["dispatchedFingerprints"]) == 2
replayed_a = module.select(brain(harness=["harness"]), ledger_b, ["demo"])
assert replayed_a["eligibleProviders"] == [], replayed_a
assert replayed_a["suppressedRepeatProviders"] == ["demo"], replayed_a

# Legacy last-only ledgers remain safe after schema migration.
legacy = {
    "providers": {
        "demo": {
            "lastDispatchedFingerprint": fp,
            "dispatchCount": 1,
        }
    }
}
legacy_repeat = module.select(brain(harness=["harness"]), legacy, ["demo"])
assert legacy_repeat["eligibleProviders"] == [], legacy_repeat

execution_plan = {
    "executions": [
        {
            "lane": "BRAIN_LEARNING",
            "owner": "BRAIN_LEARNING",
            "repairScope": "learning",
            "capabilityStrategy": "unknown",
            "transportSignature": "not-applicable",
            "dispatchAllowed": True,
            "providers": ["learn-only"],
        },
        {
            "lane": "CORE_CLIENT_LEARNING",
            "owner": "CORE_CLIENT_TRANSPORT",
            "repairScope": "harness-compatibility",
            "capabilityStrategy": "html_scraper",
            "transportSignature": "browser-profile-only-both-networks",
            "strategyBlueprint": "native_tls_browser_differential_v1",
            "dispatchAllowed": True,
            "providers": ["harness-only"],
        },
    ]
}
plan_first = module.select_execution_plan(
    execution_plan,
    {"providers": {}},
    lane="BRAIN_LEARNING",
    requested=["learn-only"],
)
assert plan_first["eligibleProviders"] == ["learn-only"], plan_first

# An omitted filter means the whole lane, but an explicitly supplied empty
# (e.g. invalid-only) filter must fail closed rather than selecting everyone.
unfiltered = module.select_execution_plan(
    execution_plan, {"providers": {}}, lane="BRAIN_LEARNING",
)
assert unfiltered["eligibleProviders"] == ["learn-only"], unfiltered
invalid_only = module.select_execution_plan(
    execution_plan, {"providers": {}}, lane="BRAIN_LEARNING", requested=[],
)
assert invalid_only["eligibleProviders"] == [], invalid_only
assert module._requested("bad/path", brain()) == []
assert module._requested("", brain()) == ["demo", "harness"]

# Exercise the CLI, where a user-supplied invalid value is sanitized to [].
with tempfile.TemporaryDirectory() as tmp:
    directory = Path(tmp)
    plan_file = directory / "plan.json"
    brain_file = directory / "brain.json"
    ledger_file = directory / "ledger.json"
    output_file = directory / "selection.json"
    plan_file.write_text(json.dumps(execution_plan), encoding="utf-8")
    brain_file.write_text(json.dumps(brain()), encoding="utf-8")
    ledger_file.write_text('{"providers":{}}', encoding="utf-8")
    for command, source_flag, source in (
        ("select", "--brain", brain_file),
        ("select-plan", "--plan", plan_file),
    ):
        args = [
            sys.executable, str(SCRIPT), command,
            source_flag, str(source),
            "--ledger", str(ledger_file),
            "--providers", "bad/path",
            "--output", str(output_file),
        ]
        if command == "select-plan":
            args.extend(["--lane", "BRAIN_LEARNING"])
        subprocess.run(args, check=True, capture_output=True, text=True)
        result = json.loads(output_file.read_text(encoding="utf-8"))
        assert result["eligibleProviders"] == [], (command, result)

plan_ledger = module.mark_dispatched({"providers": {}}, plan_first, repair_run_id="auto-1")
plan_repeat = module.select_execution_plan(
    execution_plan,
    plan_ledger,
    lane="BRAIN_LEARNING",
    requested=["learn-only"],
)
assert plan_repeat["eligibleProviders"] == [], plan_repeat
assert plan_repeat["suppressedRepeatProviders"] == ["learn-only"], plan_repeat

memory_v1 = {
    "experimentMemory": {
        "entries": [{
            "providerId": "learn-only",
            "failureClass": "search_gap",
            "signature": "search-gap-v1",
            "profile": "adaptive_runtime_recovery",
            "experimentVariant": 1,
            "experimentGeneration": 1,
            "strategyImplementationFingerprint": "a" * 64,
            "executionObserved": True,
            "lastOutcome": "rejected",
            "attempts": 1,
            "failures": 1,
        }]
    }
}
progress_v1 = module.select_execution_plan(
    execution_plan,
    plan_ledger,
    lane="BRAIN_LEARNING",
    requested=["learn-only"],
    learning_memory=memory_v1,
)
assert progress_v1["eligibleProviders"] == ["learn-only"], progress_v1
assert progress_v1["eligible"][0]["fingerprint"] != plan_first["eligible"][0]["fingerprint"]
assert progress_v1["eligible"][0]["learningExperimentEpochHash"]
ledger_v1 = module.mark_dispatched(plan_ledger, progress_v1, learning_run_id="learn-v1")

repeat_v1 = module.select_execution_plan(
    execution_plan,
    ledger_v1,
    lane="BRAIN_LEARNING",
    requested=["learn-only"],
    learning_memory=memory_v1,
)
assert repeat_v1["eligibleProviders"] == [], repeat_v1
assert repeat_v1["suppressedRepeatProviders"] == ["learn-only"], repeat_v1

memory_counter_only = json.loads(json.dumps(memory_v1))
memory_counter_only["experimentMemory"]["entries"][0]["attempts"] = 99
memory_counter_only["experimentMemory"]["entries"][0]["failures"] = 99
counter_repeat = module.select_execution_plan(
    execution_plan,
    ledger_v1,
    lane="BRAIN_LEARNING",
    requested=["learn-only"],
    learning_memory=memory_counter_only,
)
assert counter_repeat["eligibleProviders"] == [], counter_repeat

memory_v2 = json.loads(json.dumps(memory_v1))
memory_v2["experimentMemory"]["entries"].append({
    "providerId": "learn-only",
    "failureClass": "search_gap",
    "signature": "search-gap-v1",
    "profile": "adaptive_runtime_recovery",
    "experimentVariant": 2,
    "experimentGeneration": 2,
    "strategyImplementationFingerprint": "b" * 64,
    "executionObserved": True,
    "lastOutcome": "rejected",
})
progress_v2 = module.select_execution_plan(
    execution_plan,
    ledger_v1,
    lane="BRAIN_LEARNING",
    requested=["learn-only"],
    learning_memory=memory_v2,
)
assert progress_v2["eligibleProviders"] == ["learn-only"], progress_v2
assert progress_v2["eligible"][0]["fingerprint"] != progress_v1["eligible"][0]["fingerprint"]

# A new validated skill identity learned by one sibling re-opens another
# provider in the same execution-plan family once, even when that sibling's own
# experiment epoch did not change. Counters/provider membership alone do not.
family_execution_plan = {
    "executions": [{
        "lane": "BRAIN_LEARNING",
        "owner": "BRAIN_LEARNING",
        "repairScope": "learning",
        "capabilityStrategy": "mixed_embed_resolver",
        "transportSignature": "not-applicable",
        "dispatchAllowed": True,
        "providers": ["family-a", "family-b"],
    }]
}
family_baseline = module.select_execution_plan(
    family_execution_plan,
    {"providers": {}},
    lane="BRAIN_LEARNING",
    requested=["family-b"],
)
assert family_baseline["eligibleProviders"] == ["family-b"], family_baseline
family_ledger = module.mark_dispatched(
    {"providers": {}}, family_baseline, learning_run_id="family-baseline"
)
family_repeat = module.select_execution_plan(
    family_execution_plan,
    family_ledger,
    lane="BRAIN_LEARNING",
    requested=["family-b"],
)
assert family_repeat["eligibleProviders"] == [], family_repeat

family_memory_v1 = {
    "learnedSkills": {
        "chain:family-profile": {
            "id": "chain:family-profile",
            "failureClass": "chain_terminal_gap",
            "profile": "chain_terminal_extractor_v1",
            "validated": True,
            "providers": ["family-a"],
            "capabilityStrategies": ["mixed_embed_resolver"],
            "successCount": 1,
            "failureCount": 0,
        }
    }
}
family_progress = module.select_execution_plan(
    family_execution_plan,
    family_ledger,
    lane="BRAIN_LEARNING",
    requested=["family-b"],
    learning_memory=family_memory_v1,
)
assert family_progress["eligibleProviders"] == ["family-b"], family_progress
assert family_progress["eligible"][0]["learningExperimentEpochHash"] == ""
assert family_progress["eligible"][0]["learningFamilyEpochHash"]
assert (
    family_progress["eligible"][0]["fingerprint"]
    != family_baseline["eligible"][0]["fingerprint"]
)
family_ledger_v1 = module.mark_dispatched(
    family_ledger, family_progress, learning_run_id="family-skill-v1"
)

family_counter_only = json.loads(json.dumps(family_memory_v1))
family_counter_only["learnedSkills"]["chain:family-profile"]["successCount"] = 99
family_counter_only["learnedSkills"]["chain:family-profile"]["providers"].append("family-b")
family_counter_repeat = module.select_execution_plan(
    family_execution_plan,
    family_ledger_v1,
    lane="BRAIN_LEARNING",
    requested=["family-b"],
    learning_memory=family_counter_only,
)
assert family_counter_repeat["eligibleProviders"] == [], family_counter_repeat

family_memory_v2 = json.loads(json.dumps(family_memory_v1))
family_memory_v2["learnedSkills"]["chain:new-family-profile"] = {
    "id": "chain:new-family-profile",
    "failureClass": "chain_terminal_gap",
    "profile": "media_response_shape_inference_v1",
    "validated": True,
    "providers": ["family-a"],
    "capabilityStrategies": ["mixed_embed_resolver"],
    "successCount": 1,
    "failureCount": 0,
}
family_progress_v2 = module.select_execution_plan(
    family_execution_plan,
    family_ledger_v1,
    lane="BRAIN_LEARNING",
    requested=["family-b"],
    learning_memory=family_memory_v2,
)
assert family_progress_v2["eligibleProviders"] == ["family-b"], family_progress_v2
assert (
    family_progress_v2["eligible"][0]["learningFamilyEpochHash"]
    != family_progress["eligible"][0]["learningFamilyEpochHash"]
)

wrong_family_memory = json.loads(json.dumps(family_memory_v1))
wrong_family_memory["learnedSkills"]["chain:family-profile"]["providers"] = ["other-provider"]
wrong_family = module.select_execution_plan(
    family_execution_plan,
    family_ledger,
    lane="BRAIN_LEARNING",
    requested=["family-b"],
    learning_memory=wrong_family_memory,
)
assert wrong_family["eligibleProviders"] == [], wrong_family

memory_unavailable = json.loads(json.dumps(memory_v1))
memory_unavailable["experimentMemory"]["entries"].append({
    "providerId": "learn-only",
    "failureClass": "search_gap",
    "signature": "search-gap-v1",
    "profile": "future_profile_v9",
    "experimentVariant": 9,
    "experimentGeneration": 9,
    "executionObserved": False,
    "lastOutcome": "profile_unavailable",
})
unavailable_repeat = module.select_execution_plan(
    execution_plan,
    ledger_v1,
    lane="BRAIN_LEARNING",
    requested=["learn-only"],
    learning_memory=memory_unavailable,
)
assert unavailable_repeat["eligibleProviders"] == [], unavailable_repeat

# The newest causal group can close itself after all bounded production variants
# plus the final Learning generations have executed negatively. Older exhausted
# groups must not block a newer cause, so the gate evaluates only the newest group.
policy = {
    "production": {
        "negativeExperimentMemory": {
            "rotateExperimentAfterFailures": 1,
            "maxVariantsPerSignature": 5,
            "finalVariantGeneration": 2,
            "maxLearningGenerationsPerSignature": 5,
        }
    }
}
exhausted_entries = []
for variant in range(4):
    exhausted_entries.append({
        "providerId": "learn-only",
        "failureClass": "search_gap",
        "signature": "search-gap-exhausted",
        "profile": "adaptive_runtime_recovery",
        "experimentVariant": variant,
        "experimentGeneration": 1,
        "strategyImplementationFingerprint": (hex(variant + 1)[2:] * 64)[:64],
        "executionObserved": True,
        "causalExerciseObserved": True,
        "lastOutcome": "rejected",
        "successes": 0,
        "consecutiveFailures": 1,
        "lastSeenAt": f"2026-11-28T08:0{variant}:00+00:00",
    })
for generation in range(2, 6):
    exhausted_entries.append({
        "providerId": "learn-only",
        "failureClass": "search_gap",
        "signature": "search-gap-exhausted",
        "profile": "adaptive_runtime_recovery",
        "experimentVariant": 4,
        "experimentGeneration": generation,
        "strategyImplementationFingerprint": (hex(generation + 8)[2:] * 64)[:64],
        "executionObserved": True,
        "causalExerciseObserved": True,
        "lastOutcome": "rejected",
        "successes": 0,
        "consecutiveFailures": 1,
        "lastSeenAt": f"2026-11-28T08:{generation + 10:02d}:00+00:00",
    })
exhausted_memory = {"experimentMemory": {"entries": exhausted_entries}}
exhausted_selection = module.select_execution_plan(
    execution_plan,
    {"providers": {}},
    lane="BRAIN_LEARNING",
    requested=["learn-only"],
    learning_memory=exhausted_memory,
    learning_policy=policy,
)
assert exhausted_selection["eligibleProviders"] == [], exhausted_selection
assert exhausted_selection["suppressedExhaustedProviders"] == ["learn-only"], exhausted_selection

# Exhaustion is provider-local. A newly learned sibling skill is a distinct
# causal method and may reopen the exhausted provider once.
exhausted_family_plan = {
    "executions": [{
        "lane": "BRAIN_LEARNING",
        "owner": "BRAIN_LEARNING",
        "repairScope": "learning",
        "capabilityStrategy": "mixed_embed_resolver",
        "transportSignature": "not-applicable",
        "dispatchAllowed": True,
        "providers": ["learn-only", "learn-sibling"],
    }]
}
exhausted_with_family_skill = json.loads(json.dumps(exhausted_memory))
exhausted_with_family_skill["learnedSkills"] = {
    "family:new-terminal-method": {
        "id": "family:new-terminal-method",
        "failureClass": "search_gap",
        "profile": "document_request_contract_mining_v2",
        "validated": True,
        "providers": ["learn-sibling"],
        "capabilityStrategies": ["mixed_embed_resolver"],
        "successCount": 1,
        "failureCount": 0,
    }
}
family_reopens_exhausted = module.select_execution_plan(
    exhausted_family_plan,
    {"providers": {}},
    lane="BRAIN_LEARNING",
    requested=["learn-only"],
    learning_memory=exhausted_with_family_skill,
    learning_policy=policy,
)
assert family_reopens_exhausted["eligibleProviders"] == ["learn-only"], family_reopens_exhausted
assert family_reopens_exhausted["suppressedExhaustedProviders"] == [], family_reopens_exhausted
assert family_reopens_exhausted["eligible"][0]["learningFamilyEpochHash"]

newer_cause_memory = json.loads(json.dumps(exhausted_memory))
newer_cause_memory["experimentMemory"]["entries"].append({
    "providerId": "learn-only",
    "failureClass": "playback_context_gap",
    "signature": "newer-not-exhausted",
    "profile": "adaptive_runtime_recovery",
    "experimentVariant": 0,
    "experimentGeneration": 1,
    "strategyImplementationFingerprint": "f" * 64,
    "executionObserved": True,
    "causalExerciseObserved": True,
    "lastOutcome": "rejected",
    "successes": 0,
    "consecutiveFailures": 1,
    "lastSeenAt": "2026-11-28T09:00:00+00:00",
})
newer_cause = module.select_execution_plan(
    execution_plan,
    {"providers": {}},
    lane="BRAIN_LEARNING",
    requested=["learn-only"],
    learning_memory=newer_cause_memory,
    learning_policy=policy,
)
assert newer_cause["eligibleProviders"] == ["learn-only"], newer_cause
assert newer_cause["suppressedExhaustedProviders"] == [], newer_cause

harness_plan = module.select_execution_plan(
    execution_plan,
    {"providers": {}},
    lane="CORE_CLIENT_LEARNING",
    requested=["harness-only"],
)
assert harness_plan["eligibleProviders"] == ["harness-only"], harness_plan

missing = {
    "deferredLearningProviders": ["unknown"],
    "waves": [{"batches": [{"brain": {"plans": {
        "x": {
            "providerId": "unknown",
            "failureClass": "unknown_failure",
            "signature": "unknown-sig",
            "allowedProfiles": [],
        }
    }}}]}],
}
closed = module.select(missing, {"providers": {}}, ["unknown"])
assert closed["eligibleProviders"] == [], closed
assert closed["suppressedMissingFingerprintProviders"] == ["unknown"], closed

# Keep the automatic dispatcher wired to the tested read-only causal selector.
# A blank planned cohort must not invoke select-plan without a filter (which
# would otherwise select every provider in that lane).
autopilot = (ROOT / ".github/workflows/provider-brain-autopilot.yml").read_text(encoding="utf-8")
assert "id: learning-gate" in autopilot
assert 'if [ -n "$PLANNED_LEARNING" ]; then' in autopilot
assert 'if [ -n "$PLANNED_HARNESS" ]; then' in autopilot
assert "--lane BRAIN_LEARNING" in autopilot
assert "--lane CORE_CLIENT_LEARNING" in autopilot
assert "LEARNING: ${{ steps.learning-gate.outputs.learning }}" in autopilot
assert "HARNESS: ${{ steps.learning-gate.outputs.harness }}" in autopilot
assert 'test -s "$ledger"' in autopilot
assert "brain-learning/proposals:engine_v2/learning/latest.json" in autopilot
assert 'learning_args+=(--learning-memory "$learning_memory")' in autopilot
assert "FIELD_PROVIDER_AUTOPILOT_LEARNING_MEMORY" in autopilot

# Fast Repair must not launch an unchanged unresolved cohort directly into
# routine Learning. FORCE is an explicit exception and is still independently
# governed by its targeted proof contracts.
fast_workflow = (ROOT / ".github/workflows/provider-fast-repair.yml").read_text(encoding="utf-8")
assert 'if [ "$force_mode" != "true" ]; then' in fast_workflow
assert "provider_learning_dispatch_gate.py select" in fast_workflow
assert '--brain automation/provider-brain-repair-latest.json' in fast_workflow
assert '--ledger "$ledger"' in fast_workflow
assert "brain-learning/proposals:engine_v2/learning/dispatch-ledger.json" in fast_workflow
assert "main-migration-fallback" in fast_workflow
assert '--providers "$learn_handoff_csv"' in fast_workflow
assert 'if [ -z "$eligible_csv" ]; then' in fast_workflow
assert 'ELIGIBLE_CSV="$eligible_csv"' in fast_workflow
assert 'LEARNING_SELECTION="${selection:-}"' in fast_workflow
family_dispatch = (ROOT / "scripts/dispatch_learning_family_cohorts.sh").read_text(encoding="utf-8")
assert '-f target_providers="$cohort_filter"' in family_dispatch
assert 'LEARNING_SELECTION="${LEARNING_SELECTION:-}"' in family_dispatch
assert 'args+=(-f dispatch_fingerprint="$dispatch_fingerprint")' in family_dispatch
assert 'gh workflow run brain-learning-lab.yml "${args[@]}"' in family_dispatch
assert 'MAX_COHORTS="${MAX_COHORTS:-8}"' in family_dispatch
assert '--status queued' in family_dispatch
assert '--status in_progress' in family_dispatch
assert '--json displayTitle' in family_dispatch
assert 'grep -Fq "$dispatch_fingerprint"' in family_dispatch
assert 'reason=fingerprint-in-flight' in family_dispatch
assert 'reason=inflight-query-unavailable' in family_dispatch
learning_workflow = (ROOT / ".github/workflows/brain-learning-lab.yml").read_text(encoding="utf-8")
assert "run-name: LEARN |" in learning_workflow
assert "inputs.dispatch_fingerprint || 'untracked'" in learning_workflow
assert 'brain-learning/proposals:engine_v2/learning/latest.json' in family_dispatch
assert '--learning-memory "$learning_memory"' in family_dispatch
assert 'FIELD_BRAIN_LEARNING_FAMILY_MEMORY' in family_dispatch
assert 'reason=no-new-causal-strategy' in fast_workflow
assert 'reason=causal-gate-error persisted=true' in fast_workflow
assert 'reason=invalid-causal-selection persisted=true' in fast_workflow
assert 'if ! python scripts/provider_learning_dispatch_gate.py select' in fast_workflow
assert 'if ! eligible_csv="$(python -c' in fast_workflow

# Representative current Fast Repair debt: failure causes alone are not new
# executable strategies. The entire unchanged cohort must fail closed, but a
# genuinely new profile for one provider must remain eligible.
stalled_ids = [
    "4khdhub", "allanime", "animesalt", "animesultra",
    "animevost-fr", "flemmix", "mallumv", "moviebox",
    "moviesmod", "vidfast", "vostfree", "yflix",
]
stalled_plans = {
    provider: {
        "providerId": provider,
        "failureClass": "route_proven_gap",
        "signature": "measured-current-byte-failure",
        "allowedProfiles": [],
        "llmAdvisorStrategy": "",
        "llmAdvisorProfile": "",
        "llmAdvisorExperimentFingerprint": "",
    }
    for provider in stalled_ids
}
stalled_brain = {
    "deferredLearningProviders": stalled_ids,
    "waves": [{"batches": [{"brain": {"plans": stalled_plans}}]}],
}
stalled_selection = module.select(stalled_brain, {"providers": {}}, stalled_ids)
assert stalled_selection["eligibleProviderCount"] == 0, stalled_selection
assert stalled_selection["suppressedMissingFingerprintProviders"] == sorted(stalled_ids)
stalled_plans["mallumv"]["allowedProfiles"] = ["new-terminal-extractor-v2"]
new_method = module.select(stalled_brain, {"providers": {}}, stalled_ids)
assert new_method["eligibleProviders"] == ["mallumv"], new_method


# The executed player-frontier handoff is a *new* causal method. A generic
# Repair plan fingerprint must not hide an untried same-origin script fetch.
# Neither arbitrary handoff claims nor transport-only counters may dispatch it.
script_brain = brain()
script_brain["processedProviders"] = ["demo"]
script_brain["learningHandoffProviders"] = ["demo"]
script_brain["learningPreferredHandoffs"] = {"demo": {
    "profile": "external_player_script_request_bootstrap_v1",
    "failureClass": "media_extraction_gap",
    "reason": "player_html_has_unfetched_same_origin_script_resources",
    "sourceProfile": "adaptive_runtime_recovery",
    "proofAuthority": False,
    "publicationAuthority": False,
    "deepestStage": "player",
    "playerResponseKinds": ["html"],
    "providerRequestDelta": 140,
    "successfulProviderRequestDelta": 130,
    "successfulPlayerResponseCount": 11,
    "successfulPlayerResponseDelta": 11,
    "playerScriptResourceCount": 80,
    "playerScriptResourceOrigins": ["same_origin"],
    "externalScriptBootstrapRequestCount": 0,
}}
script_brain["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"] = [
    {"provider": "demo", "round": 1, "profile": "adaptive_runtime_recovery",
     "phase": "attempts", "status": "generated",
     "parentSha256": "a" * 64, "repairSha256": "b" * 64},
    {"provider": "demo", "round": 1, "profile": "adaptive_runtime_recovery",
     "phase": "exploration_progress", "repairSha256": "b" * 64},
]
script_selection = module.select(script_brain, ledger, ["demo"])
assert script_selection["eligibleProviders"] == ["demo"], script_selection

# Current Repair artifact family: a search/chain candidate genuinely reached
# a successful HTML player but still yielded no media. Unlike a count-only
# claim, schedule the untried document request executor only when the exact
# generated child SHA and its Deep exploration SHA agree.
document_brain = json.loads(json.dumps(script_brain))
document_brain["learningPreferredHandoffs"]["demo"] = {
    "profile": "document_request_contract_mining_v2",
    "failureClass": "media_extraction_gap",
    "reason": "chain_candidate_reached_successful_player_response_without_terminal_media",
    "sourceProfile": "search_contract_inference_v1",
    "proofAuthority": False,
    "publicationAuthority": False,
    "deepestStage": "player",
    "playerResponseKinds": ["html"],
    "providerRequestDelta": 200,
    "successfulProviderRequestDelta": 176,
    "successfulPlayerResponseCount": 16,
    "successfulPlayerResponseDelta": 16,
    "playerScriptResourceOrigins": ["cross_origin"],
}
document_brain["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"] = [
    {"provider": "demo", "round": 1, "profile": "search_contract_inference_v1",
     "phase": "attempts", "status": "generated",
     "parentSha256": "a" * 64, "repairSha256": "b" * 64},
    {"provider": "demo", "round": 1, "profile": "search_contract_inference_v1",
     "phase": "exploration_progress", "repairSha256": "b" * 64},
]
document_selection = module.select(document_brain, ledger, ["demo"])
assert document_selection["eligibleProviders"] == ["demo"], document_selection
assert {
    key: document_selection["eligible"][0][key]
    for key in ("executedCausalFailureClass", "executedCausalSourceProfile",
                "executedCausalSuccessorProfile")
} == {
    "executedCausalFailureClass": "media_extraction_gap",
    "executedCausalSourceProfile": "search_contract_inference_v1",
    "executedCausalSuccessorProfile": "document_request_contract_mining_v2",
}
assert "executedCausalSuccessorProfile" not in first["eligible"][0]
document_fp = document_selection["eligible"][0]["fingerprint"]
assert len(document_fp) == 64
assert document_fp != script_selection["eligible"][0]["fingerprint"]
document_marked = module.mark_dispatched(ledger, document_selection)
assert module.select(document_brain, document_marked, ["demo"])["suppressedRepeatProviders"] == ["demo"]
document_brain["learningPreferredHandoffs"]["demo"]["providerRequestDelta"] = 220
assert module.select(document_brain, document_marked, ["demo"])["suppressedRepeatProviders"] == ["demo"]

for invalid in (
    "not-processed", "not-handoff", "no-player", "json-only",
    "missing-delta", "boolean-count", "wrong-source", "wrong-reason",
    "missing-generated", "wrong-generated-hash", "wrong-progress-hash",
    "wrong-progress-round", "wrong-progress-profile", "successor-already-executed",
):
    bad = json.loads(json.dumps(document_brain))
    handoff = bad["learningPreferredHandoffs"]["demo"]
    attempts = bad["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"]
    if invalid == "not-processed":
        bad["processedProviders"] = []
    elif invalid == "not-handoff":
        bad["learningHandoffProviders"] = []
    elif invalid == "no-player":
        handoff["successfulPlayerResponseCount"] = 0
    elif invalid == "json-only":
        handoff["playerResponseKinds"] = ["json"]
    elif invalid == "missing-delta":
        handoff["successfulPlayerResponseDelta"] = 0
    elif invalid == "boolean-count":
        handoff["providerRequestDelta"] = True
    elif invalid == "wrong-source":
        handoff["sourceProfile"] = "untrusted_generic_v1"
    elif invalid == "wrong-reason":
        handoff["reason"] = "player_html_has_unfetched_same_origin_script_resources"
    elif invalid == "missing-generated":
        attempts.pop(0)
    elif invalid == "wrong-generated-hash":
        attempts[0]["parentSha256"] = ""
    elif invalid == "wrong-progress-hash":
        attempts[1]["repairSha256"] = "c" * 64
    elif invalid == "wrong-progress-round":
        attempts[1]["round"] = 2
    elif invalid == "wrong-progress-profile":
        attempts[1]["profile"] = "adaptive_runtime_recovery"
    elif invalid == "successor-already-executed":
        attempts.append({
            "provider": "demo", "round": 2,
            "profile": "document_request_contract_mining_v2", "phase": "rejected",
        })
    assert module.executed_player_handoff_fingerprint("demo", bad) is None, invalid

# Equivalent current-byte success from another known executable source is
# eligible without hardcoding any individual provider or stream domain.
sibling = json.loads(json.dumps(document_brain))
sibling["learningPreferredHandoffs"]["demo"]["sourceProfile"] = "proven_route_terminal_traversal_v1"
for attempt in sibling["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"]:
    attempt["profile"] = "proven_route_terminal_traversal_v1"
sibling_selection = module.select(sibling, ledger, ["demo"])
assert sibling_selection["eligibleProviders"] == ["demo"], sibling_selection
assert sibling_selection["eligible"][0]["fingerprint"] != document_fp
# A real Fast source used terminal_transition_graph_v2 (and the family
# includes v1..v14). The next document extractor must inherit that executed
# source without a provider-name special case, but an invented v99 may not.
for installed in ("terminal_transition_graph_v2", "terminal_transition_graph_v14"):
    family = json.loads(json.dumps(document_brain))
    family["learningPreferredHandoffs"]["demo"]["sourceProfile"] = installed
    for attempt in family["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"]:
        attempt["profile"] = installed
    selected_family = module.select(family, ledger, ["demo"])
    assert selected_family["eligibleProviders"] == ["demo"], selected_family
    invalid_family = json.loads(json.dumps(family))
    invalid_family["learningPreferredHandoffs"]["demo"]["sourceProfile"] = "terminal_transition_graph_v99"
    for attempt in invalid_family["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"]:
        attempt["profile"] = "terminal_transition_graph_v99"
    assert module.executed_player_handoff_fingerprint("demo", invalid_family) is None

# A real 67movies Fast child ran route_transition_graph_v2. It must not be
# dropped by the Learning dispatcher simply because the source family
# advanced beyond v1. Only actually installed v1..v52 may be admitted.
for installed in ("route_transition_graph_v2", "route_transition_graph_v52"):
    route_family = json.loads(json.dumps(script_brain))
    route_family["learningPreferredHandoffs"]["demo"]["sourceProfile"] = installed
    for attempt in route_family["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"]:
        attempt["profile"] = installed
    route_selection = module.select(route_family, ledger, ["demo"])
    assert route_selection["eligibleProviders"] == ["demo"], (installed, route_selection)
    assert route_selection["eligible"][0]["executedCausalSourceProfile"] == installed
    for unavailable in ("route_transition_graph_v0", "route_transition_graph_v53",
                        "route_transition_graph_v99", "route_transition_graph_v02"):
        invalid_route = json.loads(json.dumps(route_family))
        invalid_route["learningPreferredHandoffs"]["demo"]["sourceProfile"] = unavailable
        for attempt in invalid_route["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"]:
            attempt["profile"] = unavailable
        assert module.executed_player_handoff_fingerprint("demo", invalid_route) is None, unavailable

script_fp = script_selection["eligible"][0]["fingerprint"]
assert script_fp != fp and len(script_fp) == 64
script_ledger = module.mark_dispatched(ledger, script_selection)
assert module.select(script_brain, script_ledger, ["demo"])["suppressedRepeatProviders"] == ["demo"]
script_brain["learningPreferredHandoffs"]["demo"]["playerScriptResourceCount"] = 180
assert module.select(script_brain, script_ledger, ["demo"])["suppressedRepeatProviders"] == ["demo"]

# Real 13 December Fast #49153541218: Corsflix generated/explored a
# terminal_transition_graph_v1 child reaching an HTML player with 0 streams.
# The historical ledger already contains the coarse fingerprint below; old
# routing suppressed a different, source-attested exact child as a repeat.
# Neither this fixture nor dispatch authority claims native playback.
corsflix = json.loads(json.dumps(script_brain))
corsflix["processedProviders"] = ["corsflix"]
corsflix["learningHandoffProviders"] = ["corsflix"]
corsflix_parent = "77c7dcfd039c1340d739461c7270e506b3da610000ded7ad9b0caf859d900afd"
corsflix_child = "dc98fa4ca84724bee380fe3a1d0212ca976217f5313a53d8862289a62d08d54f"
corsflix_handoff = dict(corsflix["learningPreferredHandoffs"]["demo"])
corsflix_handoff.update({
    "sourceProfile": "terminal_transition_graph_v1",
    "sourceParentSha256": corsflix_parent,
    "sourceChildSha256": corsflix_child,
    "sourceChildRound": 1,
    "providerRequestDelta": 186,
    "successfulProviderRequestDelta": 154,
    "successfulPlayerResponseCount": 10,
    "successfulPlayerResponseDelta": 10,
    "playerScriptResourceCount": 20,
})
corsflix["learningPreferredHandoffs"] = {"corsflix": corsflix_handoff}
corsflix["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"] = [
    {"provider": "corsflix", "round": 1, "profile": "terminal_transition_graph_v1",
     "phase": "attempts", "status": "generated",
     "parentSha256": corsflix_parent, "repairSha256": corsflix_child},
    {"provider": "corsflix", "round": 1, "profile": "terminal_transition_graph_v1",
     "phase": "exploration_progress", "repairSha256": corsflix_child},
]
historical_corsflix_coarse = "cba095d64066be34df8b88f4a63b538c674c951374287b82102038c0ffa80813"
legacy_corsflix = json.loads(json.dumps(corsflix))
for field in ("sourceParentSha256", "sourceChildSha256", "sourceChildRound"):
    legacy_corsflix["learningPreferredHandoffs"]["corsflix"].pop(field)
assert module.executed_player_handoff_fingerprint("corsflix", legacy_corsflix)[0] == historical_corsflix_coarse
corsflix_ledger = {"providers": {"corsflix": {
    "dispatchedFingerprints": [historical_corsflix_coarse],
}}}
assert module.select(legacy_corsflix, corsflix_ledger, ["corsflix"])["eligibleProviders"] == []
corsflix_selected = module.select(corsflix, corsflix_ledger, ["corsflix"])
assert corsflix_selected["eligibleProviders"] == ["corsflix"], corsflix_selected
exact_fp = corsflix_selected["eligible"][0]["fingerprint"]
assert exact_fp != historical_corsflix_coarse
corsflix_dispatched = module.mark_dispatched(corsflix_ledger, corsflix_selected)
assert module.select(corsflix, corsflix_dispatched, ["corsflix"])["suppressedRepeatProviders"] == ["corsflix"]

# A different child becomes a distinct experiment only with fresh matching
# generated+explored telemetry. Plain counters, malformed claims, or hash
# drift never restart an exhausted strategy.
new_child = json.loads(json.dumps(corsflix))
new_digest = "e" * 64
new_child["learningPreferredHandoffs"]["corsflix"]["sourceChildSha256"] = new_digest
for entry in new_child["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"]:
    entry["repairSha256"] = new_digest
new_selected = module.select(new_child, corsflix_dispatched, ["corsflix"])
assert new_selected["eligibleProviders"] == ["corsflix"], new_selected
assert new_selected["eligible"][0]["fingerprint"] != exact_fp
for field, value in (
    ("sourceChildSha256", "f" * 64),
    ("sourceParentSha256", "a" * 64),
    ("sourceChildRound", 2),
    ("sourceChildSha256", "invalid"),
    ("sourceParentSha256", corsflix_child),
    ("sourceChildRound", True),
):
    bad = json.loads(json.dumps(corsflix))
    bad["learningPreferredHandoffs"]["corsflix"][field] = value
    assert module.executed_player_handoff_fingerprint("corsflix", bad) is None, (field, value)
for absent in ("sourceParentSha256", "sourceChildSha256", "sourceChildRound"):
    bad = json.loads(json.dumps(corsflix))
    bad["learningPreferredHandoffs"]["corsflix"].pop(absent)
    assert module.executed_player_handoff_fingerprint("corsflix", bad) is None, absent
bad_progress = json.loads(json.dumps(corsflix))
bad_progress["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"][1]["repairSha256"] = "f" * 64
assert module.executed_player_handoff_fingerprint("corsflix", bad_progress) is None

continuation = json.loads(json.dumps(script_brain))
continuation["learningPreferredHandoffs"]["demo"].update({
    "profile": "player_response_continuation_v1",
    "reason": "external_player_script_http_2xx_without_executed_continuation",
    "sourceProfile": "external_player_script_request_bootstrap_v1",
})
next_selection = module.select(continuation, script_ledger, ["demo"])
assert next_selection["eligibleProviders"] == ["demo"], next_selection
assert next_selection["eligible"][0]["fingerprint"] != script_fp
assert module.select(continuation, module.mark_dispatched(script_ledger, next_selection), ["demo"])["eligibleProviders"] == []

for invalid in ("not-processed", "not-handoff", "proof-authority", "unregistered-profile",
                "mismatched-reason", "executed-successor", "wrong-child-sha",
                "missing-generated", "not-reached-player", "wrong-script-origin"):
    bad = json.loads(json.dumps(script_brain))
    if invalid == "not-processed":
        bad["processedProviders"] = []
    elif invalid == "not-handoff":
        bad["learningHandoffProviders"] = []
    elif invalid == "proof-authority":
        bad["learningPreferredHandoffs"]["demo"]["proofAuthority"] = True
    elif invalid == "unregistered-profile":
        bad["learningPreferredHandoffs"]["demo"]["profile"] = "untrusted_successor_v1"
    elif invalid == "mismatched-reason":
        bad["learningPreferredHandoffs"]["demo"]["reason"] = "external_player_script_http_2xx_without_executed_continuation"
    elif invalid == "wrong-child-sha":
        bad["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"][1]["repairSha256"] = "c" * 64
    elif invalid == "missing-generated":
        bad["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"].pop(0)
    elif invalid == "not-reached-player":
        bad["learningPreferredHandoffs"]["demo"]["successfulPlayerResponseDelta"] = 0
    elif invalid == "wrong-script-origin":
        bad["learningPreferredHandoffs"]["demo"]["playerScriptResourceOrigins"] = ["cross_origin"]
    else:
        bad["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"] = [{
            "provider": "demo", "profile": "external_player_script_request_bootstrap_v1",
            "phase": "rejected",
        }]
    assert module.executed_player_handoff_fingerprint("demo", bad) is None, invalid

# A valid executed successor can be scheduled even when the last Repair plan
# is exhausted and exposes no executable allowedProfiles.
no_generic_method = json.loads(json.dumps(script_brain))
no_generic_method["waves"][0]["batches"][0]["brain"]["plans"]["demo-key"]["allowedProfiles"] = []
assert module.select(no_generic_method, ledger, ["demo"])["eligibleProviders"] == ["demo"]

print("Provider Learning causal dispatch gate tests passed")
