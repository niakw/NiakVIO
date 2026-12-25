#!/usr/bin/env python3
from __future__ import annotations

import copy
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_brain_learning_queue.py"
spec = importlib.util.spec_from_file_location("brain_learning_queue_ledger", SCRIPT)
assert spec and spec.loader
queue = importlib.util.module_from_spec(spec)
spec.loader.exec_module(queue)

plan = {
    "providerId": "synthetic-ledger",
    "failureClass": "chain_terminal_gap",
    "signature": "sig-g3",
    "experimentVariant": 4,
    "experimentGeneration": 3,
    "capabilityStrategy": "html_scraper",
    "observedPipelineStage": "player",
    "action": "probe-targeted-repair",
    "allowedProfiles": ["chain_terminal_extractor_v1_g3"],
}
repair = {
    "attemptedProfiles": ["chain_terminal_extractor_v1_g3"],
    "report": {
        "rounds": [{
            "attempts": [{
                "parent_key": "published:synthetic-ledger",
                "profile": "chain_terminal_extractor_v1_g3",
                "status": "generated",
                "brain_plan": plan,
            }],
            "accepted": [],
            "exploration_progress": [],
            "rejected": [{
                "parent_key": "published:synthetic-ledger",
                "profile": "chain_terminal_extractor_v1_g3",
                "reason": "required_category_playable_proof:anime",
                "brain_plan": plan,
            }],
        }]
    },
}
rows = queue.phase_experiment_entries(
    "synthetic-ledger",
    plan,
    repair,
    {"status": "no_streams"},
)
assert len(rows) == 1, rows
row = rows[0]
assert row["experimentVariant"] == 4, row
assert row["experimentGeneration"] == 3, row
assert row["profile"] == "chain_terminal_extractor_v1_g3", row
assert row["lastOutcome"] == "rejected", row
assert row["failures"] == 1 and row["consecutiveFailures"] == 1, row
assert row["memoryRole"] == "fair-share-exact-experiment-ledger", row
assert row["executionObserved"] is True, row

# A planned profile that cannot even materialize must retain the exact causal
# generation identity instead of falling back to g1/v0.
g4_plan = {
    **plan,
    "experimentGeneration": 4,
    "allowedProfiles": ["chain_terminal_extractor_v1_g4"],
}
unavailable = queue.phase_experiment_entries(
    "synthetic-ledger",
    g4_plan,
    {"attemptedProfiles": [], "report": {"rounds": []}},
    {"status": "no_streams"},
)
assert len(unavailable) == 1, unavailable
assert unavailable[0]["experimentVariant"] == 4, unavailable
assert unavailable[0]["experimentGeneration"] == 4, unavailable
assert unavailable[0]["profile"] == "chain_terminal_extractor_v1_g4", unavailable
assert unavailable[0]["lastOutcome"] == "profile_unavailable", unavailable
assert unavailable[0]["executionObserved"] is False, unavailable

# Planner action labels may change when a selected causal profile cannot
# materialize. The exact selected g/v/profile is still durable negative
# experiment evidence and must advance the next phase.
deferred_plan = {
    **g4_plan,
    "action": "collect-more-evidence",
}
deferred_unavailable = queue.phase_experiment_entries(
    "synthetic-ledger",
    deferred_plan,
    {"attemptedProfiles": [], "report": {"rounds": []}},
    {"status": "unresolved"},
)
assert len(deferred_unavailable) == 1, deferred_unavailable
assert deferred_unavailable[0]["experimentGeneration"] == 4, deferred_unavailable
assert deferred_unavailable[0]["profile"] == "chain_terminal_extractor_v1_g4", deferred_unavailable
assert deferred_unavailable[0]["lastOutcome"] == "profile_unavailable", deferred_unavailable

# Fingerprinted meta-gap experiments are executable hypotheses, not aliases for
# the generic profile/generation. Persist the exact fingerprint so the JS
# planner's failedFingerprint() and three-fingerprint causal budget can work.
meta_plan = {
    **plan,
    "failureClass": "unknown_failure",
    "signature": "sig-meta-gap",
    "profile": "adaptive_runtime_recovery",
    "allowedProfiles": ["adaptive_runtime_recovery"],
    "llmAdvisorExperimentFingerprint": "a" * 64,
    "llmAdvisorGuidanceKind": "meta-gap-synthesis",
    "llmAdvisorMetaGapGeneration": 0,
}
meta_repair = {
    "attemptedProfiles": ["adaptive_runtime_recovery"],
    "report": {
        "rounds": [{
            "attempts": [{
                "profile": "adaptive_runtime_recovery",
                "status": "generated",
                "brain_plan": meta_plan,
            }],
            "accepted": [],
            "exploration_progress": [],
            "rejected": [{
                "profile": "adaptive_runtime_recovery",
                "reason": "safety_gate:no_playable_proof",
                "brain_plan": meta_plan,
            }],
        }]
    },
}
meta_rows = queue.phase_experiment_entries(
    "synthetic-ledger", meta_plan, meta_repair, {"status": "no_streams"},
)
assert len(meta_rows) == 1, meta_rows
assert meta_rows[0]["llmAdvisorExperimentFingerprint"] == "a" * 64, meta_rows
assert meta_rows[0]["llmAdvisorGuidanceKind"] == "meta-gap-synthesis", meta_rows
assert meta_rows[0]["llmAdvisorMetaGapGeneration"] == 0, meta_rows
assert meta_rows[0]["llmAdvisorExperiment"] == {}, meta_rows

from brain_llm_experiment import fingerprint as experiment_fingerprint
valid_meta_experiment = {
    "routePolicy": "owned_plus_peer",
    "recipePolicy": "current_plus_provider",
    "roleOrder": ["api", "search", "detail", "player", "source", "episode", "other"],
    "terminalOnly": False,
    "aliasSearch": True,
    "responseSalvage": True,
    "documentRequestMining": True,
    "sessionBootstrap": True,
    "maxDepth": 5,
    "maxPages": 24,
    "maxEmbeds": 24,
    "maxRecipePasses": 5,
}
valid_meta_fp = experiment_fingerprint(valid_meta_experiment)
valid_meta_plan = {
    **meta_plan,
    "llmAdvisorExperimentFingerprint": valid_meta_fp,
    "llmAdvisorExperiment": valid_meta_experiment,
}
valid_meta_repair = copy.deepcopy(meta_repair)
for bucket in ("attempts", "rejected"):
    valid_meta_repair["report"]["rounds"][0][bucket][0]["brain_plan"] = valid_meta_plan
valid_meta_rows = queue.phase_experiment_entries(
    "synthetic-ledger", valid_meta_plan, valid_meta_repair, {"status": "no_streams"},
)
assert valid_meta_rows[0]["llmAdvisorExperiment"] == valid_meta_experiment, valid_meta_rows
mismatch_plan = {**valid_meta_plan, "llmAdvisorExperimentFingerprint": "f" * 64}
mismatch_repair = copy.deepcopy(valid_meta_repair)
for bucket in ("attempts", "rejected"):
    mismatch_repair["report"]["rounds"][0][bucket][0]["brain_plan"] = mismatch_plan
mismatch_rows = queue.phase_experiment_entries(
    "synthetic-ledger", mismatch_plan, mismatch_repair, {"status": "no_streams"},
)
assert mismatch_rows[0]["llmAdvisorExperiment"] == {}, mismatch_rows

meta_plan_2 = {
    **meta_plan,
    "llmAdvisorExperimentFingerprint": "b" * 64,
    "llmAdvisorMetaGapGeneration": 1,
}
meta_repair_2 = {
    "attemptedProfiles": ["adaptive_runtime_recovery"],
    "report": {
        "rounds": [{
            "attempts": [{
                "profile": "adaptive_runtime_recovery",
                "status": "generated",
                "brain_plan": meta_plan_2,
            }],
            "accepted": [],
            "exploration_progress": [],
            "rejected": [{
                "profile": "adaptive_runtime_recovery",
                "reason": "safety_gate:no_playable_proof",
                "brain_plan": meta_plan_2,
            }],
        }]
    },
}
meta_rows_2 = queue.phase_experiment_entries(
    "synthetic-ledger", meta_plan_2, meta_repair_2, {"status": "no_streams"},
)
meta_state = {
    "publicationAllowed": False,
    "productionWritesAllowed": False,
    "experimentMemory": {"schemaVersion": 1, "entries": []},
}
meta_state = queue.merge_phase_learning_state(meta_state, meta_rows)
meta_state = queue.merge_phase_learning_state(meta_state, meta_rows_2)
stored_meta = meta_state["experimentMemory"]["entries"]
assert len(stored_meta) == 2, stored_meta
assert {row["llmAdvisorExperimentFingerprint"] for row in stored_meta} == {"a" * 64, "b" * 64}, stored_meta
assert {row["llmAdvisorMetaGapGeneration"] for row in stored_meta} == {0, 1}, stored_meta
meta_state = queue.merge_phase_learning_state(meta_state, meta_rows)
stored_meta = meta_state["experimentMemory"]["entries"]
assert len(stored_meta) == 2, stored_meta
by_fp = {row["llmAdvisorExperimentFingerprint"]: row for row in stored_meta}
assert by_fp["a" * 64]["attempts"] == 2, by_fp
assert by_fp["b" * 64]["attempts"] == 1, by_fp

# Non-publishable progress is still durable experiment evidence and raw endpoint
# or credential-shaped text must never enter cross-phase memory.
progress_repair = {
    "attemptedProfiles": ["chain_terminal_extractor_v1_g3"],
    "report": {
        "rounds": [{
            "attempts": [{
                "profile": "chain_terminal_extractor_v1_g3",
                "status": "generated",
            }],
            "accepted": [],
            "exploration_progress": [{
                "profile": "chain_terminal_extractor_v1_g3",
                "reason": "sandbox_diagnostic_progress:provider-requests https://secret.example authorization=abc",
            }],
            "rejected": [],
        }]
    },
}
progress = queue.phase_experiment_entries(
    "synthetic-ledger",
    plan,
    progress_repair,
    {"status": "no_streams"},
)[0]
assert progress["lastOutcome"] == "exploration_progress_nonpublishable", progress
assert progress["progresses"] == 1, progress
assert "secret.example" not in progress["lastReason"], progress
assert "abc" not in progress["lastReason"], progress
assert "<url>" in progress["lastReason"], progress
assert "<redacted>" in progress["lastReason"], progress

# A child acceptance is positive memory only when the independent final Lab also
# reaches strict playable proof.
accepted_repair = {
    "attemptedProfiles": ["chain_terminal_extractor_v1_g3"],
    "report": {
        "rounds": [{
            "attempts": [{"profile": "chain_terminal_extractor_v1_g3", "status": "generated"}],
            "accepted": [{"profile": "chain_terminal_extractor_v1_g3", "reason": "strict_playable_stream_improvement"}],
            "exploration_progress": [],
            "rejected": [],
        }]
    },
}
not_playable = queue.phase_experiment_entries(
    "synthetic-ledger", plan, accepted_repair, {"status": "no_streams"}
)[0]
assert not_playable["successes"] == 0, not_playable
assert not_playable["lastOutcome"] == "rejected", not_playable

playable = queue.phase_experiment_entries(
    "synthetic-ledger", plan, accepted_repair, {"status": "playable"}
)[0]
assert playable["successes"] == 1, playable
assert playable["failures"] == 0 and playable["consecutiveFailures"] == 0, playable
assert playable["lastOutcome"] == "accepted", playable

# Real 46710792051 FshareTV: Quick accepted a 0->6 improvement, but its
# two-stream per-client Lab was non-authoritative. The previous ledger
# incorrectly stored successes=1 and resolved=true despite the strict
# proposal properly rejecting it. This MUST remain an identity-safe,
# source-pinned diagnostic candidate only until official native/deep proof.
provisional_quick = {
    **accepted_repair,
    "report": {"rounds": [{
        "attempts": [{"profile": "chain_terminal_extractor_v1_g3", "status": "generated"}],
        "accepted": [{
            "profile": "chain_terminal_extractor_v1_g3",
            "reason": "provisional_quick_runtime_improvement",
            "streams_playable_after": 6,
            "durable_promotion_eligible": False,
            "identity_strict_reason": "identity_gate:no_positive_content_identity_proof",
            "sha256": "b" * 64,
            "quickPositiveFixtureCoordinates": ["movie:12345:0:0"],
            "brain_plan": {**plan, "parentArtifactSha256": "a" * 64},
        }],
        "exploration_progress": [],
        "rejected": [],
    }]},
}
quick_lab = {
    "status": "playable", "labMode": "learning-quick",
    "coreIsAuthoritative": False, "firstDeclaredType": "movie",
}
quick_rows = queue.phase_experiment_entries(
    "synthetic-ledger", plan, provisional_quick, quick_lab,
)
assert len(quick_rows) == 1, quick_rows
quick_row = quick_rows[0]
assert quick_row["successes"] == 0 and quick_row["failures"] == 0, quick_row
assert quick_row["progresses"] == 1, quick_row
assert quick_row["lastOutcome"] == "provisional_quick_candidate_unverified", quick_row
assert quick_row["lastReason"] == "quick_candidate_requires_strict_identity_and_native_replay", quick_row
assert queue.positive_learning_candidate_proof(provisional_quick, quick_lab) == "provisional"
assert queue.positive_learning_candidate_proof(provisional_quick, {"status": "unresolved"}) == "none"
assert queue.positive_learning_candidate_proof(accepted_repair, quick_lab) == "durable"
quick_descriptor = queue.provisional_replay_descriptor(
    "synthetic-ledger", plan, provisional_quick, quick_lab,
)
assert quick_descriptor == {
    "providerId": "synthetic-ledger",
    "profile": "chain_terminal_extractor_v1_g3",
    "parentArtifactSha256": "a" * 64,
    "candidateSha256": "b" * 64,
    "fixtureType": "movie",
    "reason": "quick_candidate_requires_strict_identity_and_native_replay",
    "publicationAllowed": False,
    "proofAuthority": False,
}, quick_descriptor
assert queue.provisional_replay_descriptor(
    "synthetic-ledger", plan, provisional_quick, {"status": "unresolved"},
) is None

# FrenchStream-style counterexample: 8/2 Quick accepted but all clients empty.
# The same-child 45s result is an exact negative differential, not a decoded
# positive or an unexecuted generic causal-capability failure. Before that
# replay completes, reserve inconclusive debt without poisoning memory.
strict_quick_child = {**provisional_quick, "validationStatus": "validated"}
quick_client_zero = {
    "status": "runtime_empty",
    "clients": {device: {"runtimeStreams":0} for device in ("tv","desktop","mobile")},
    "fixtureCoordinate": "movie:12345:0:0",
}
timed_parity = queue.phase_experiment_entries(
    "synthetic-ledger", plan, strict_quick_child,
    {**quick_client_zero, "quickClientParity":{
        "shortTimeoutMs":12000, "longTimeoutMs":45000,
        "replayedSameFixture":True, "proofAuthority":False,
        "publicationAuthority":False, "nativePlaybackAuthority":False,
    }},
)[0]
assert timed_parity["successes"] == 0 and timed_parity["failures"] == 1, timed_parity
assert timed_parity["lastOutcome"] == "rejected", timed_parity
assert timed_parity["lastReason"] == "quick_candidate_client_parity_gap_after_45s", timed_parity
assert timed_parity["executionObserved"] is True, timed_parity
pending_parity = queue.phase_experiment_entries(
    "synthetic-ledger", plan, strict_quick_child,
    {**quick_client_zero, "quickClientParity":{
        "status":"not_executed_budget", "proofAuthority":False,
        "publicationAuthority":False, "nativePlaybackAuthority":False,
    }},
)[0]
assert pending_parity["successes"] == 0 and pending_parity["failures"] == 0, pending_parity
assert pending_parity["lastOutcome"] == "executed_inconclusive", pending_parity
assert pending_parity["lastReason"] == "quick_candidate_client_parity_pending_budget", pending_parity
missing_source = copy.deepcopy(strict_quick_child)
missing_source["report"]["rounds"][0]["accepted"][0]["quickPositiveFixtureCoordinates"]=[]
unmatched = queue.phase_experiment_entries(
    "synthetic-ledger", plan, missing_source,
    {**quick_client_zero,"quickClientParity":{"longTimeoutMs":45000,"replayedSameFixture":True}},
)[0]
assert unmatched["lastOutcome"] == "executed_inconclusive" and unmatched["failures"] == 0
assert unmatched["lastReason"] == "quick_candidate_fixture_scope_unmatched"
different_episode = queue.phase_experiment_entries(
    "synthetic-ledger", plan, strict_quick_child,
    {**quick_client_zero,"fixtureCoordinate":"movie:54321:0:0",
     "quickClientParity":{"longTimeoutMs":45000,"replayedSameFixture":True}},
)[0]
assert different_episode["lastReason"] == "quick_candidate_fixture_scope_unmatched"
assert different_episode["failures"] == 0

assert not any("http" in row["lastReason"].casefold()
               for row in (timed_parity, pending_parity))


legacy_quick = {**quick_row,
    "successes": 1, "progresses": 0, "lastOutcome": "accepted",
    "lastReason": "provisional_quick_runtime_improvement",
}
bogus_family = "chain_terminal_gap:chain_terminal_extractor_v1_g3:family:quicksample"
previous_quick_state = {
    "learnedSkills": {
        bogus_family: {
            "id": bogus_family, "failureClass": "chain_terminal_gap",
            "profile": "chain_terminal_extractor_v1_g3",
            "providers": ["synthetic-ledger"], "successCount": 1,
            "validated": True, "autoApply": False,
        },
        "search_gap:verified": {
            "id": "search_gap:verified", "failureClass": "search_gap",
            "profile": "validated_true_profile", "providers": ["other-provider"],
            "successCount": 3, "validated": True,
        },
    },
    "experimentMemory": {"entries": [legacy_quick]},
}
scrubbed = queue.scrub_legacy_provisional_positive_memory(previous_quick_state)
assert scrubbed["experimentMemory"]["entries"][0]["successes"] == 0
assert scrubbed["experimentMemory"]["entries"][0]["progresses"] >= 1
assert scrubbed["experimentMemory"]["entries"][0]["lastOutcome"] == "provisional_quick_candidate_unverified"
assert bogus_family not in scrubbed["learnedSkills"]
assert "search_gap:verified" in scrubbed["learnedSkills"]
assert scrubbed["publicationAllowed"] is False
assert previous_quick_state["experimentMemory"]["entries"][0]["successes"] == 1
merged_demoted = queue.merge_phase_learning_state(previous_quick_state, [quick_row])
same_entry = merged_demoted["experimentMemory"]["entries"][0]
assert same_entry["successes"] == 0 and same_entry["lastOutcome"] == "provisional_quick_candidate_unverified"
assert bogus_family not in merged_demoted["learnedSkills"]

slice_exhausted = queue.phase_experiment_entries(
    "synthetic-ledger",
    plan,
    accepted_repair,
    {"status": "fair_share_slice_exhausted"},
)[0]
assert slice_exhausted["successes"] == 0, slice_exhausted
assert slice_exhausted["failures"] == 0, slice_exhausted
assert slice_exhausted["consecutiveFailures"] == 0, slice_exhausted
assert slice_exhausted["lastOutcome"] == "executed_inconclusive", slice_exhausted
assert slice_exhausted["lastReason"] == "strict_lab_not_completed_due_fair_share_budget", slice_exhausted
assert slice_exhausted["executionObserved"] is True, slice_exhausted

workflow = (ROOT / ".github" / "workflows" / "brain-learning-lab.yml").read_text(encoding="utf-8")
assert "--runtime-experiment-memory brain-sandbox/health-output/runtime-experiment-memory.json" in workflow
assert "brain-sandbox/health-output/runtime-experiment-memory.json" in workflow
assert "--runtime-experiment-memory automation/brain-repair-memory.json" not in workflow



# A child may already have replanned to the next post-g5 strategy after the
# experiment it actually executed failed. The ledger must attribute the failure
# to the event's plan snapshot and must not pre-fail the unexecuted replan.
executed_g5 = {
    **plan,
    "signature": "sig-g5",
    "experimentGeneration": 5,
    "allowedProfiles": ["chain_terminal_extractor_v1_g5"],
}
next_evolved = {
    **executed_g5,
    "repairType": "evolved_strategy",
    "strategyEscalated": True,
    "learningDisposition": "execute_bounded_evolved_strategy",
    "allowedProfiles": ["terminal_request_program_inference_v1"],
}
replanned_repair = {
    "attemptedProfiles": ["chain_terminal_extractor_v1_g5"],
    "report": {
        "rounds": [{
            "attempts": [{
                "profile": "chain_terminal_extractor_v1_g5",
                "status": "generated",
                "brain_plan": executed_g5,
            }],
            "accepted": [],
            "exploration_progress": [],
            "rejected": [{
                "profile": "chain_terminal_extractor_v1_g5",
                "reason": "no_validated_improvement",
                "brain_plan": executed_g5,
            }],
        }]
    },
}
replanned_rows = queue.phase_experiment_entries(
    "synthetic-ledger",
    next_evolved,
    replanned_repair,
    {"status": "no_streams"},
)
assert len(replanned_rows) == 1, replanned_rows
assert replanned_rows[0]["profile"] == "chain_terminal_extractor_v1_g5", replanned_rows
assert replanned_rows[0]["experimentGeneration"] == 5, replanned_rows
assert replanned_rows[0]["signature"] == "sig-g5", replanned_rows
assert all(row["profile"] != "terminal_request_program_inference_v1" for row in replanned_rows)

# Exact outcomes become an in-memory, read-only Learning prior immediately so
# the next attempt can advance instead of replaying the same generation.
phase_state = {
    "publicationAllowed": False,
    "productionWritesAllowed": False,
    "experimentMemory": {"schemaVersion": 1, "entries": []},
}
phase_state = queue.merge_phase_learning_state(phase_state, replanned_rows)
stored = phase_state["experimentMemory"]["entries"]
assert len(stored) == 1 and stored[0]["failures"] == 1, stored
phase_state = queue.merge_phase_learning_state(phase_state, replanned_rows)
stored = phase_state["experimentMemory"]["entries"]
assert len(stored) == 1, stored
assert stored[0]["failures"] == 2 and stored[0]["consecutiveFailures"] == 2, stored
assert phase_state["publicationAllowed"] is False
assert phase_state["productionWritesAllowed"] is False

# Fair-share remains one attempt for ordinary work, but a finite evolved
# strategy family may consume the remainder of the same provider slice.
assert queue.should_continue_evolved_frontier(next_evolved, 1) is True
assert queue.should_continue_evolved_frontier(next_evolved, 2) is True
assert queue.should_continue_evolved_frontier(next_evolved, 3) is False

# Progressive family dispatch isolates an unproven oracle in its own workflow.
# That oracle may use the same bounded slice for up to three distinct
# phase-memory-advanced hypotheses; sibling/fanout work still rotates after one.
ordinary_oracle = {
    **executed_g5,
    "repairType": "provider_runtime",
    "experimentVariant": 2,
    "experimentGeneration": 1,
    "experimentGenerationLimit": 5,
    "experimentExhausted": False,
}
assert queue.should_continue_evolved_frontier(ordinary_oracle, 1) is False
assert queue.should_continue_bounded_oracle(
    ordinary_oracle, 1, isolated_oracle=True
) is True
assert queue.should_continue_bounded_oracle(
    ordinary_oracle, 2, isolated_oracle=True
) is True
assert queue.should_continue_bounded_oracle(
    ordinary_oracle, 3, isolated_oracle=True
) is False
# A real causal frontier on attempt three earns one—and only one—same-run
# convergence attempt. Ordinary/no-progress and sibling work remain unchanged.
assert queue.should_continue_bounded_oracle(
    ordinary_oracle, 3, isolated_oracle=True, last_attempt_causal_progress=True
) is True
assert queue.should_continue_bounded_oracle(
    ordinary_oracle, 4, isolated_oracle=True, last_attempt_causal_progress=True
) is False
assert queue.should_continue_bounded_oracle(
    ordinary_oracle, 3, isolated_oracle=False, last_attempt_causal_progress=True
) is False
assert queue.should_continue_bounded_oracle(
    ordinary_oracle, 1, isolated_oracle=False
) is False
assert queue.should_continue_bounded_oracle(
    {**ordinary_oracle, "experimentExhausted": True},
    1,
    isolated_oracle=True,
) is False

# Stable profile/method names across variants are not duplicate experiments.
identity_repair = {
    "attemptedProfiles": ["chain_terminal_extractor_v1"],
    "attemptedMethods": ["branch_body_edit"],
}
identity_v1 = queue.learning_attempt_identity(
    {**ordinary_oracle, "signature": "sig-a", "experimentVariant": 1},
    identity_repair,
)
identity_v2 = queue.learning_attempt_identity(
    {**ordinary_oracle, "signature": "sig-a", "experimentVariant": 2},
    identity_repair,
)
identity_v2_repeat = queue.learning_attempt_identity(
    {**ordinary_oracle, "signature": "sig-a", "experimentVariant": 2},
    identity_repair,
)
assert identity_v1 and identity_v2
assert identity_v1 != identity_v2
assert identity_v2 == identity_v2_repeat
assert queue.learning_attempt_identity({}, {"attemptedProfiles": [], "attemptedMethods": []}) == ()

# The executable loop must use the bounded-oracle continuation in both normal
# and route-refresh paths; the old evolved-only gate silently limited ordinary
# isolated oracles to one attempt.
source = (ROOT / "scripts/run_brain_learning_queue.py").read_text(encoding="utf-8")
loop_tail = source[source.index("# Multi-provider Fast-Handoff still rotates"):]
assert "not should_continue_bounded_oracle(" in loop_tail
assert "not should_continue_evolved_frontier(" not in loop_tail.split("if isinstance(route_refresh",1)[0]
assert "seen_experiment_identities" in loop_tail
assert "FIELD_BRAIN_EXPERIMENT_REPEAT_GUARD" in loop_tail

# A no-byte generation attempt must be able to feed the next bounded oracle
# hypothesis instead of unconditionally terminating the single-provider slice.
source = (ROOT / "scripts/run_brain_learning_queue.py").read_text(encoding="utf-8")
no_mut_start = source.index('"FIELD_BRAIN_LAB_SKIPPED "')
no_mut_end = source.index("full_registry = load_json(full_registry_path, {})", no_mut_start)
no_mut_block = source[no_mut_start:no_mut_end]
assert "FIELD_BRAIN_GENERATION_FALLBACK" in no_mut_block
assert "seen_experiment_identities.add(experiment_identity)" in no_mut_block
assert "should_continue_bounded_oracle(" in no_mut_block
assert "continue" in no_mut_block
assert "generationAttemptObserved" in source

# The first attempt may still report the exact final g5 strategy it just ran.
# That boundary must receive one continuation so phase memory can expose and
# execute the newly unlocked evolved strategy in the next sandbox process.
final_g5 = {
    **executed_g5,
    "repairType": "provider_runtime",
    "experimentGenerationLimit": 5,
    "experimentExhausted": False,
}
assert queue.should_continue_evolved_frontier(final_g5, 1) is True
assert queue.should_continue_evolved_frontier(final_g5, 2) is True
assert queue.should_continue_evolved_frontier(final_g5, 3) is False
assert queue.should_continue_evolved_frontier(
    {**final_g5, "experimentGeneration": 4},
    1,
) is False
assert queue.should_continue_evolved_frontier(
    {**next_evolved, "repairType": "provider_runtime", "experimentGenerationLimit": 0},
    1,
) is False

source = SCRIPT.read_text(encoding="utf-8")
assert "phase_learning_state_path" in source
assert "merge_phase_learning_state(" in source
assert "fastRepairHandoffMaxOracleAttemptsPerProviderThisPhase" in source
assert "fastRepairHandoffMaxEvolvedAttemptsPerProviderThisPhase" in source
assert "incomplete_entries = phase_experiment_entries(" in source
assert "strict_lab_not_completed_due_fair_share_budget" in source

# Deep keeps the final safety rejection and the causal exploration verdict as
# separate facts. The phase ledger must preserve both so same-run replanning
# can change mechanism without weakening the safety gate.
amplification_repair = {
    "attemptedProfiles": ["player_media_extractor_v1_g3"],
    "report": {"rounds": [{
        "attempts": [{
            "profile": "player_media_extractor_v1_g3",
            "status": "generated",
            "brain_plan": plan,
        }],
        "accepted": [],
        "exploration_progress": [],
        "rejected": [{
            "profile": "player_media_extractor_v1_g3",
            "reason": "safety_gate:no_playable_proof",
            "exploration_reason": "exploration_request_amplification_without_frontier",
            "streams_returned_before": 0,
            "streams_returned_after": 0,
            "streams_playable_before": 0,
            "streams_playable_after": 0,
            "identity_contradictions_before": 0,
            "identity_contradictions_after": 0,
            "brain_plan": plan,
        }],
    }]}
}
amplification_rows = queue.phase_experiment_entries(
    "synthetic-ledger", plan, amplification_repair, {"status": "no_streams"},
)
assert len(amplification_rows) == 1, amplification_rows
assert amplification_rows[0]["lastReason"] == "safety_gate:no_playable_proof", amplification_rows
assert amplification_rows[0]["lastExecutionEvidence"]["explorationReason"] == "exploration_request_amplification_without_frontier", amplification_rows
assert amplification_rows[0]["executionObserved"] is True, amplification_rows

# A sandbox profile can be selected and fail before child bytes exist. Its
# generation attempt is useful rotation evidence, but NOT executed-negative
# authority. Replaying a different executor must not inherit a false failure.
not_generated_repair = {
    "attemptedProfiles": ["chain_terminal_extractor_v1_g3"],
    "report": {
        "rounds": [{
            "attempts": [{
                "profile": "chain_terminal_extractor_v1_g3",
                "status": "not_generated",
                "reason": "structural_profile_made_no_change",
                "brain_plan": plan,
            }],
            "accepted": [],
            "exploration_progress": [],
            "rejected": [],
        }]
    },
}
generation_rows = queue.phase_experiment_entries(
    "synthetic-ledger", plan, not_generated_repair, {"status": "no_streams"},
)
assert len(generation_rows) == 1, generation_rows
assert generation_rows[0]["lastOutcome"] == "not_generated", generation_rows
assert generation_rows[0]["executionObserved"] is False, generation_rows
assert generation_rows[0]["generationAttemptObserved"] is True, generation_rows

# Real failed execution still outranks a later no-child attempt for the same
# profile fingerprint. Reversed order must yield identical safe semantics.
for first, second in ((generation_rows, rows), (rows, generation_rows)):
    test_state = {
        "publicationAllowed": False,
        "productionWritesAllowed": False,
        "experimentMemory": {"schemaVersion": 1, "entries": []},
    }
    test_state = queue.merge_phase_learning_state(test_state, first)
    test_state = queue.merge_phase_learning_state(test_state, second)
    observed = test_state["experimentMemory"]["entries"]
    assert len(observed) == 1, observed
    assert observed[0]["executionObserved"] is True, observed
    assert observed[0]["lastOutcome"] == "rejected", observed
    assert observed[0]["generationAttemptObserved"] is True, observed
    assert test_state["publicationAllowed"] is False
    assert test_state["productionWritesAllowed"] is False


# The writer dates only an executed child; generation-only debt cannot alter
# that date, verdict, causal flag or evidence even when merged afterwards.
assert not generation_rows[0]["lastObservedAt"], generation_rows
assert rows[0]["lastObservedAt"], rows
dated_execution = {**rows[0], "lastSeenAt": "2026-11-28T08:00:00Z",
    "lastObservedAt": "2026-11-28T08:00:00Z", "causalExerciseObserved": True,
    "lastExecutionEvidence": {"explorationReason": "synthetic-executed"}}
dated_generation = {**generation_rows[0], "lastSeenAt": "2026-11-28T12:00:00Z",
    "causalExerciseObserved": False, "lastExecutionEvidence": {}}
for first, second in ((dated_execution, dated_generation), (dated_generation, dated_execution)):
    result = queue.merge_phase_learning_state({}, [first])
    result = queue.merge_phase_learning_state(result, [second])
    stored = result["experimentMemory"]["entries"][0]
    assert stored["lastObservedAt"] == dated_execution["lastObservedAt"], stored
    assert stored["lastSeenAt"] == dated_generation["lastSeenAt"], stored
    assert stored["lastExecutionEvidence"] == dated_execution["lastExecutionEvidence"], stored
    assert stored["causalExerciseObserved"] is True, stored
    assert stored["lastOutcome"] == dated_execution["lastOutcome"], stored

# Legacy no-child memory incorrectly marked executionObserved=true. It cannot
# turn repeated generation-only failures into fake terminal replay evidence.
legacy_state = {
    "publicationAllowed": False,
    "productionWritesAllowed": False,
    "experimentMemory": {
        "schemaVersion": 1,
        "entries": [{**generation_rows[0], "executionObserved": True}],
    },
}
merged = queue.merge_phase_learning_state(legacy_state, generation_rows)
assert merged["experimentMemory"]["entries"][0]["executionObserved"] is False, merged
assert merged["experimentMemory"]["entries"][0]["lastOutcome"] == "not_generated", merged


# A healthy exact published parent must never become negative provider memory
# merely because the internal repair child observes a contradictory zero-stream
# baseline before mutation.
published_row = {
    "id": "healthy-parent",
    "status": "healthy",
    "evidence": {
        "streams_playable": 2,
        "provider_server_accessible": True,
        "provider_server_successful_response": True,
    },
    "tests": [
        {"streams_returned": 2, "streams_playable": 2},
    ],
}
published_info = queue.diagnostic(published_row)
assert published_info["published_streams_playable"] == 2, published_info
assert published_info["published_streams_returned"] == 2, published_info

# A health baseline observed on different bytes must never seed Learning.
duplicate_health_row = {
    **published_row,
    "tests": [
        {
            "fixture": {"category": "movie", "tmdbId": "27205", "label": "Inception"},
            "host_results": [{
                "playback_verified": True,
                "payload_verified": True,
                "media_duration_seconds": 3728.725,
            }],
        },
        {
            "fixture": {"category": "tv", "tmdbId": "1396", "label": "Breaking Bad S01E01"},
            "host_results": [{
                "playback_verified": True,
                "payload_verified": True,
                "media_duration_seconds": 3728.725,
            }],
        },
    ],
}
duplicate_info = queue.diagnostic(duplicate_health_row)
assert duplicate_info["health_cross_fixture_duplicate_duration"] is True, duplicate_info
payload_conflict = queue.baseline_payload_conflict(duplicate_info)
assert payload_conflict is not None, payload_conflict
assert payload_conflict["providerMutationAttempted"] is False, payload_conflict
conflict_state = {}
conflict_queue = {"pendingProviders": ["wookafr"], "completedInCycle": []}
conflict_result = queue.defer_baseline_payload_conflict(
    "wookafr", conflict_state, duplicate_info, conflict_queue, payload_conflict
)
assert conflict_result["attempts"] == [], conflict_result
assert conflict_result["finalLab"] is None, conflict_result
assert conflict_state["lastStatus"] == "baseline_payload_conflict", conflict_state
assert conflict_queue["pendingProviders"] == [], conflict_queue
assert conflict_queue["baselinePayloadConflictDeferredProviders"] == ["wookafr"], conflict_queue
same_fixture_row = {**duplicate_health_row, "tests": [
    duplicate_health_row["tests"][0], duplicate_health_row["tests"][0],
]}
assert queue.baseline_payload_conflict(queue.diagnostic(same_fixture_row)) is None

transport_health_row = {
    **published_row,
    "status": "blocked",
    "evidence": {
        "provider_server_accessible": True,
        "provider_server_successful_response": False,
        "failure_classes": ["provider_http_blocked"],
    },
}
transport_info = queue.diagnostic(transport_health_row)
assert transport_info["health_transport_inconclusive"] is True, transport_info
assert queue.baseline_transport_inconclusive(published_info) is None
for status in ("blocked", "unavailable", "provider_unreachable", "provider-unreachable"):
    row = {**published_row, "status": status}
    assert queue.baseline_transport_inconclusive(queue.diagnostic(row)) is not None, status
for failure in ("provider_http_blocked", "provider_http_unavailable", "no_provider_request_observed"):
    row = {**published_row, "evidence": {**published_row["evidence"], "failure_classes": [failure]}}
    assert queue.baseline_transport_inconclusive(queue.diagnostic(row)) is not None, failure
transport = queue.baseline_transport_inconclusive(transport_info)
assert transport is not None and transport["providerMutationAttempted"] is False, transport
transport_state = {}
transport_queue = {"pendingProviders": ["moviesmod"], "completedInCycle": []}
transport_result = queue.defer_baseline_transport_inconclusive(
    "moviesmod", transport_state, transport_info, transport_queue, transport
)
assert transport_result["attempts"] == [], transport_result
assert transport_result["finalLab"] is None, transport_result
assert transport_result["providerMutationAttempted"] is False, transport_result
assert transport_state["lastStatus"] == "baseline_transport_inconclusive", transport_state
assert transport_queue["pendingProviders"] == [], transport_queue
assert transport_queue["baselineTransportDeferredProviders"] == ["moviesmod"], transport_queue

health_sha = "a" * 64
published_row_with_sha = {**published_row, "sha256": health_sha}
info_with_sha = queue.diagnostic(published_row_with_sha)
assert info_with_sha["health_sha256"] == health_sha
same_candidate = {"sha256": health_sha}
different_candidate = {"sha256": "b" * 64}
assert queue.baseline_candidate_sha_mismatch(info_with_sha, same_candidate) is None
assert queue.baseline_candidate_sha_mismatch(info_with_sha, {}) is not None
mismatch = queue.baseline_candidate_sha_mismatch(info_with_sha, different_candidate)
assert mismatch is not None, mismatch
assert mismatch["healthSha256"] == health_sha, mismatch
assert mismatch["candidateSha256"] == "b" * 64, mismatch
assert mismatch["providerMutationAttempted"] is False, mismatch
assert queue.baseline_candidate_sha_mismatch(
    queue.diagnostic(published_row), different_candidate
) is None
mismatch_state = {}
mismatch_queue = {"pendingProviders": ["wookafr"], "completedInCycle": []}
mismatch_result = queue.defer_baseline_candidate_mismatch(
    "wookafr", mismatch_state, info_with_sha, mismatch_queue, mismatch
)
assert mismatch_result["attempts"] == [], mismatch_result
assert mismatch_result["finalLab"] is None, mismatch_result
assert mismatch_result["providerMutationAttempted"] is False, mismatch_result
assert mismatch_state["lastStatus"] == "baseline_candidate_mismatch", mismatch_state
assert mismatch_queue["pendingProviders"] == [], mismatch_queue
assert mismatch_queue["baselineCandidateMismatchDeferredProviders"] == ["wookafr"], mismatch_queue

contradictory_repair = {
    "attemptedProfiles": ["chain_terminal_extractor_v1_g3"],
    "report": {
        "rounds": [{
            "attempts": [{
                "profile": "chain_terminal_extractor_v1_g3",
                "status": "generated",
                "baseline_status": "no_streams",
                "baseline_streams_returned": 0,
                "baseline_streams_playable": 0,
                "brain_plan": plan,
            }],
            "accepted": [],
            "exploration_progress": [],
            "rejected": [{
                "profile": "chain_terminal_extractor_v1_g3",
                "reason": "safety_gate:no_playable_proof",
                "brain_plan": plan,
            }],
        }]
    },
}
contradiction = queue.repair_parent_baseline_contradiction(
    published_info,
    contradictory_repair,
)
assert contradiction is not None, contradiction
assert contradiction["publishedStreamsPlayable"] == 2, contradiction
assert contradiction["baselineStreamsPlayable"] == 0, contradiction
assert contradiction["proofAuthority"] is False, contradiction

contradiction_rows = queue.phase_experiment_entries(
    "healthy-parent",
    plan,
    contradictory_repair,
    {"status": "no_streams"},
    contradiction,
)
assert len(contradiction_rows) == 1, contradiction_rows
contradiction_row = contradiction_rows[0]
assert contradiction_row["executionObserved"] is True, contradiction_row
assert contradiction_row["lastOutcome"] == "executed_inconclusive", contradiction_row
assert contradiction_row["lastReason"] == "harness_parent_contradiction", contradiction_row
assert contradiction_row["failures"] == 0, contradiction_row
assert contradiction_row["consecutiveFailures"] == 0, contradiction_row
assert contradiction_row["causalExerciseObserved"] is False, contradiction_row
assert contradiction_row["harnessParentContradiction"] is True, contradiction_row
assert contradiction_row["harnessParentContradictionEvidence"]["publishedStreamsPlayable"] == 2

contradiction_state = {
    "publicationAllowed": False,
    "productionWritesAllowed": False,
    "experimentMemory": {"schemaVersion": 1, "entries": []},
}
contradiction_state = queue.merge_phase_learning_state(
    contradiction_state, contradiction_rows
)
contradiction_state = queue.merge_phase_learning_state(
    contradiction_state, contradiction_rows
)
stored_contradiction = contradiction_state["experimentMemory"]["entries"][0]
assert stored_contradiction["attempts"] == 2, stored_contradiction
assert stored_contradiction["failures"] == 0, stored_contradiction
assert stored_contradiction["consecutiveFailures"] == 0, stored_contradiction
assert stored_contradiction["harnessParentContradiction"] is True, stored_contradiction
assert stored_contradiction["lastOutcome"] == "executed_inconclusive", stored_contradiction

# A false-zero child parent may make a candidate look like a strict playable
# improvement. That is still inconclusive: it only recovered the already
# playable published level and must not become positive repair memory.
contradictory_accepted = {
    "attemptedProfiles": ["chain_terminal_extractor_v1_g3"],
    "report": {
        "rounds": [{
            "attempts": [{
                "profile": "chain_terminal_extractor_v1_g3",
                "status": "generated",
                "baseline_status": "no_streams",
                "baseline_streams_returned": 0,
                "baseline_streams_playable": 0,
                "brain_plan": plan,
            }],
            "accepted": [{
                "profile": "chain_terminal_extractor_v1_g3",
                "reason": "strict_playable_stream_improvement",
                "brain_plan": plan,
            }],
            "exploration_progress": [],
            "rejected": [],
        }]
    },
}
false_positive_rows = queue.phase_experiment_entries(
    "healthy-parent",
    plan,
    contradictory_accepted,
    {"status": "playable"},
    contradiction,
)
assert len(false_positive_rows) == 1, false_positive_rows
false_positive = false_positive_rows[0]
assert false_positive["successes"] == 0, false_positive
assert false_positive["failures"] == 0, false_positive
assert false_positive["lastOutcome"] == "executed_inconclusive", false_positive
assert false_positive["lastReason"] == "harness_parent_contradiction", false_positive
assert false_positive["harnessParentContradiction"] is True, false_positive

# No contradiction when the internal baseline preserves the published playable
# parent; this protects genuine negative experiments from being hidden.
matching_parent = {
    **contradictory_repair,
    "report": {
        "rounds": [{
            "attempts": [{
                "profile": "chain_terminal_extractor_v1_g3",
                "status": "generated",
                "baseline_status": "healthy",
                "baseline_streams_returned": 2,
                "baseline_streams_playable": 2,
                "brain_plan": plan,
            }],
            "accepted": [],
            "exploration_progress": [],
            "rejected": [{
                "profile": "chain_terminal_extractor_v1_g3",
                "reason": "safety_gate:no_playable_proof",
                "brain_plan": plan,
            }],
        }]
    },
}
assert queue.repair_parent_baseline_contradiction(
    published_info, matching_parent
) is None


# Client replay is reserved for executable, validated mutations. Generation-only
# debt must advance Brain memory without spending a TV/Desktop/Mobile Lab.
assert queue.repair_executable_mutation_observed({
    "validationStatus": "validated",
    "report": {"rounds": [{
        "attempts": [{"profile": "x", "status": "generated"}],
        "accepted": [], "rejected": [], "exploration_progress": [],
    }]},
}) is True
assert queue.repair_executable_mutation_observed({
    "validationStatus": "validated",
    "report": {"rounds": [{
        "attempts": [{"profile": "x", "status": "not_generated"}],
        "accepted": [], "rejected": [], "exploration_progress": [],
    }]},
}) is False

assert queue.repair_causal_progress_observed({
    "report": {"rounds": [{"exploration_progress": [{"reason": "sandbox_diagnostic_progress:provider-frontier:player"}]}]}
}) is True
assert queue.repair_causal_progress_observed({
    "report": {"rounds": [{"exploration_progress": [], "rejected": [{"reason": "no_playable"}]}]}
}) is False

assert queue.repair_executable_mutation_observed({
    "validationStatus": "rejected_incomplete_child",
    "report": {"rounds": [{
        "attempts": [{"profile": "x", "status": "generated"}],
        "accepted": [], "rejected": [], "exploration_progress": [],
    }]},
}) is False
assert queue.repair_executable_mutation_observed({
    "validationStatus": "validated",
    "report": {"rounds": [{
        "attempts": [],
        "accepted": [],
        "rejected": [{"profile": "x", "reason": "no_validated_improvement"}],
        "exploration_progress": [],
    }]},
}) is True

source = SCRIPT.read_text(encoding="utf-8")
assert "FIELD_BRAIN_LAB_SKIPPED" in source
assert '"status": "not_executed_no_mutation"' in source
assert 'repair_executable_mutation_observed(repair)' in source
assert 'state["lastFixture"] = ""' in source
assert 'state["lastClients"] = {}' in source
assert 'not in {"playable", "not_executed_no_mutation"}' in source


# The 13 December real Corsflix Fast handoff carried an observed Interstellar
# detail route. Learning's persisted fixture cursor had rotated to Avatar and
# then The Dark Knight and Guardians (three different works), so none of its
# client Labs reproduced the original route witness. Align just the *first*
# exact-source diagnostic to the immutable matching corpus fixture; do not
# infer playable content from a route or numeric identifier alone.
source_fixture = {
    "movie": [
        {"tmdbId": "19995", "mediaType": "movie", "title": "Avatar"},
        {"tmdbId": "157336", "mediaType": "movie", "title": "Interstellar", "year": 2014},
    ],
    "tv": [
        {"tmdbId": "1396", "mediaType": "tv", "title": "Breaking Bad", "season": 1, "episode": 1},
    ],
}
fast_parent = "a" * 64
fast_child = "b" * 64
real_fast = {
    "sourceLane": "FAST_REPAIR",
    "publicationAllowed": False,
    "sourceProviderArtifactSha256": fast_parent,
    "preferredSourceParentSha256": fast_parent,
    "preferredSourceChildSha256": fast_child,
    "preferredSourceObservedRequestRecipes": [
        {"method": "GET", "role": "search", "semanticType": "movie",
         "route": "/search?q={query}", "executable": True, "streamProof": False},
        {"method": "GET", "role": "detail", "semanticType": "movie",
         "route": "/movies/157336-interstellar", "executable": True, "streamProof": False},
        {"method": "GET", "role": "detail", "semanticType": "tv",
         "route": "/movies/1396-breaking-bad", "executable": True, "streamProof": False},
    ],
}
fast_restored = {
    "status": "restored_sandbox_only",
    "parentSha256": fast_parent,
    "childSha256": fast_child,
}
source_config = {"fixtures": source_fixture}
selected_movie = queue.exact_fast_source_fixture(
    source_config, real_fast, "movie", fast_restored,
)
assert selected_movie["tmdbId"] == "157336", selected_movie
selected_tv = queue.exact_fast_source_fixture(
    source_config, real_fast, "tv", fast_restored,
)
assert selected_tv["tmdbId"] == "1396" and selected_tv["episode"] == 1, selected_tv
cursor = {"fixtureCursor": {"movie": 0}}
assert queue.exact_fast_source_fixture(
    source_config, real_fast, "movie", fast_restored,
)["tmdbId"] == "157336"
assert cursor["fixtureCursor"]["movie"] == 0
assert queue.exact_fast_source_fixture(
    source_config, real_fast, "movie",
    {**fast_restored, "status": "not_restored"},
) is None
for patch in (
    {"preferredSourceChildSha256": "c" * 64},
    {"sourceProviderArtifactSha256": "c" * 64},
    {"publicationAllowed": True},
    {"sourceLane": "untrusted"},
    {"preferredSourceObservedRequestRecipes": [
        {"method": "GET", "role": "detail", "semanticType": "movie",
         "route": "https://evil.example/movies/157336-interstellar",
         "executable": True, "streamProof": False},
    ]},
    {"preferredSourceObservedRequestRecipes": [
        {"method": "GET", "role": "detail", "semanticType": "movie",
         "route": "/movies/157336-avatar",
         "executable": True, "streamProof": False},
    ]},
    {"preferredSourceObservedRequestRecipes": [
        {"method": "POST", "role": "detail", "semanticType": "movie",
         "route": "/movies/157336-interstellar",
         "executable": True, "streamProof": False},
    ]},
):
    assert queue.exact_fast_source_fixture(
        source_config, {**real_fast, **patch}, "movie", fast_restored,
    ) is None, patch

# Persist the *specific* observed no-src frontier, not a generic failed
# provider execution. This is diagnostic only and never adds negative failures.
script_plan = {**plan, "failureClass": "media_extraction_gap",
    "allowedProfiles": ["external_player_script_request_bootstrap_v1"]}
script_event = {
    "profile": "external_player_script_request_bootstrap_v1",
    "brain_plan": script_plan,
    "reason": "safety_gate:no_playable_proof",
    "network_execution": {
        "providerRequestCount": 54,
        "successfulProviderRequestCount": 53,
        "successfulPlayerResponseCount": 1,
        "playerExternalScriptTagsSeenCount": 9,
        "playerExternalScriptSrcMissingCount": 9,
        "playerExternalScriptCandidatesEmptyCount": 9,
        "playerExternalScriptSrcSeenCount": 0,
        "playerExternalScriptFetchAttemptedCount": 0,
    },
    "network_execution_delta": {
        "providerRequestDelta": 0,
        "successfulProviderRequestDelta": 2,
        "successfulPlayerResponseDelta": 0,
        "externalScriptBootstrapRequestDelta": 0,
    },
}
script_repair = {
    "attemptedProfiles": ["external_player_script_request_bootstrap_v1"],
    "report": {"rounds": [{
        "attempts": [{"profile": "external_player_script_request_bootstrap_v1",
                      "status": "generated", "brain_plan": script_plan}],
        "accepted": [], "exploration_progress": [],
        "rejected": [script_event],
    }]},
}
script_entries = queue.phase_experiment_entries(
    "corsflix", script_plan, script_repair, {"status": "unresolved"},
)
assert len(script_entries) == 1, script_entries
assert script_entries[0]["lastOutcome"] == "executed_inconclusive", script_entries
assert script_entries[0]["lastReason"] == "external_script_src_unavailable_at_executed_reader_frontier", script_entries
assert script_entries[0]["failures"] == 0, script_entries
assert script_entries[0]["networkExecutionSummary"]["playerExternalScriptSrcMissingCount"] == 9
normal_script = copy.deepcopy(script_repair)
normal_script["report"]["rounds"][0]["rejected"][0]["network_execution"]["playerExternalScriptSrcSeenCount"] = 2
normal_entries = queue.phase_experiment_entries(
    "corsflix", script_plan, normal_script, {"status": "unresolved"},
)
assert normal_entries[0]["lastReason"] == "causal_capability_not_exercised", normal_entries


# Real Kurage #49183164949: v0/v1/v2 of one unchanged
# player_response_continuation_v1 method produced zero attemptedProfiles,
# zero generated bytes and zero Lab execution. Ordinal-only rollover must
# not count as a new executable technique; stop on the repeated second
# method while keeping both non-executions as historical planning evidence.
method_seed = {
    "failureClass": "media_extraction_gap",
    "signature": "source-evidence-kurage",
    "parentArtifactSha256": "a" * 64,
    "allowedProfiles": ["player_response_continuation_v1"],
    "strategyImplementationFingerprint": "b" * 64,
}
def kurage_no_code(variant: int, generation: int = 1):
    return {
        "attemptedProfiles": [],
        "attemptedMethods": [
            f"kurage|e6fc71dc52a4131f6c31dfcc|g{generation}|v{variant}|player_response_continuation_v1"
        ],
    }
same0 = queue.no_executable_mechanism_identity(
    {**method_seed, "experimentVariant": 0}, kurage_no_code(0)
)
same1 = queue.no_executable_mechanism_identity(
    {**method_seed, "experimentVariant": 1}, kurage_no_code(1)
)
same2 = queue.no_executable_mechanism_identity(
    {**method_seed, "experimentVariant": 2}, kurage_no_code(2)
)
assert same0 and same0 == same1 == same2
assert queue.learning_attempt_identity(
    {**method_seed, "experimentVariant": 0}, kurage_no_code(0)
) != queue.learning_attempt_identity(
    {**method_seed, "experimentVariant": 1}, kurage_no_code(1)
), "legacy exact fingerprint still tracks each attempted ordinal"
for altered in (
    {**method_seed, "parentArtifactSha256": "c" * 64},
    {**method_seed, "strategyImplementationFingerprint": "d" * 64},
    {**method_seed, "llmAdvisorExperimentFingerprint": "e" * 64},
    {**method_seed, "allowedProfiles": ["other_new_executable_method_v1"]},
):
    new_key = queue.no_executable_mechanism_identity(altered, kurage_no_code(2))
    assert new_key and new_key != same0
assert queue.no_executable_mechanism_identity(
    method_seed,
    {**kurage_no_code(0), "attemptedProfiles": ["player_response_continuation_v1"]},
) == ()
assert queue.no_executable_mechanism_identity(
    method_seed, {"attemptedProfiles": [], "attemptedMethods": ["unstructured"]}
) == ()
assert queue.no_executable_mechanism_identity(
    method_seed, {"attemptedProfiles": [], "attemptedMethods": []}
) == ()

print("Brain fair-share exact experiment ledger contract passed")
