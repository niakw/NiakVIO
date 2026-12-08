#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / "scripts" / "run_brain_learning_queue.py"
spec = importlib.util.spec_from_file_location("run_brain_learning_queue_priority_test", path)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

policy = {
    "production": {
        "negativeExperimentMemory": {
            "rotateExperimentAfterFailures": 1,
            "maxVariantsPerSignature": 4,
        }
    }
}

def row(provider: str, variant: int, *, signature: str = "sig", successes: int = 0, consecutive: int = 1):
    return {
        "providerId": provider,
        "failureClass": "chain_terminal_gap",
        "signature": signature,
        "profile": "adaptive_runtime_recovery",
        "experimentVariant": variant,
        "failures": 1,
        "consecutiveFailures": consecutive,
        "successes": successes,
    }

memory = {
    "entries": [
        *[row("exhausted-a", variant) for variant in range(4)],
        *[row("partial-b", variant) for variant in range(3)],
        *[row("resolved-c", variant, successes=1) for variant in range(4)],
        row("split-d", 0, signature="one"),
        row("split-d", 1, signature="one"),
        row("split-d", 2, signature="two"),
        row("split-d", 3, signature="two"),
    ]
}
assert mod.exhausted_repair_providers(memory, policy) == ["exhausted-a"]

policy2 = {
    "production": {
        "negativeExperimentMemory": {
            "rotateExperimentAfterFailures": 2,
            "maxVariantsPerSignature": 2,
        }
    }
}
memory2 = {"entries": [
    row("needs-two", 0, consecutive=2),
    row("needs-two", 1, consecutive=2),
    row("not-yet", 0, consecutive=1),
    row("not-yet", 1, consecutive=2),
]}
assert mod.exhausted_repair_providers(memory2, policy2) == ["needs-two"]

generation_policy = {
    "production": {
        "negativeExperimentMemory": {
            "rotateExperimentAfterFailures": 1,
            "maxVariantsPerSignature": 5,
            "finalVariantGeneration": 2,
            "maxLearningGenerationsPerSignature": 5,
        }
    }
}
generation_base = [
    {**row("generation-a", variant), "experimentGeneration": 1, "executionObserved": True}
    for variant in range(4)
]
generation_partial = [
    {**row("generation-a", 4), "experimentGeneration": generation, "executionObserved": True}
    for generation in range(2, 5)
]
assert mod.exhausted_repair_providers(
    {"entries": [*generation_base, *generation_partial]}, generation_policy
) == []
generation_complete = {
    **row("generation-a", 4), "experimentGeneration": 5,
    "executionObserved": True, "lastOutcome": "rejected",
}
assert mod.exhausted_repair_providers(
    {"entries": [*generation_base, *generation_partial, generation_complete]}, generation_policy
) == ["generation-a"]
for non_execution in ("profile_unavailable", "not_generated"):
    assert mod.exhausted_repair_providers(
        {"entries": [
            *generation_base, *generation_partial,
            {**generation_complete, "lastOutcome": non_execution, "executionObserved": False},
        ]},
        generation_policy,
    ) == []

info = {
    "uhdmovies": {"status": "healthy"},
    "wookafr": {"status": "no_streams"},
    "other": {"status": "runtime_error"},
}
staged = {key: {"canonical_id": key} for key in info}
census = {"repairQueue": ["wookafr", "other"]}
current, deferred, authority = mod.current_repair_priority(
    ["uhdmovies", "other"],
    census,
    info,
    staged,
)
assert current == ["wookafr", "other"], current
assert deferred == ["other"], deferred
assert authority == "provider-census-status.json"

fallback_current, fallback_deferred, fallback_authority = mod.current_repair_priority(
    ["uhdmovies", "wookafr"],
    {},
    info,
    staged,
)
assert fallback_current == ["wookafr"], fallback_current
assert fallback_deferred == ["wookafr"], fallback_deferred
assert fallback_authority == "learning-current-observation-fallback"

ordered = mod.authoritative_learning_order(
    ["1shows", "animepahe", "wookafr", "other"],
    ["other"],
    ["wookafr", "other"],
    ["other"],
    ["1shows", "animepahe"],
    {
        "1shows": {"status": "provider_unreachable"},
        "animepahe": {"status": "provider_unreachable"},
        "wookafr": {"status": "no_streams"},
        "other": {"status": "runtime_error"},
    },
    {
        "1shows": {"canonical_id": "1shows"},
        "animepahe": {"canonical_id": "animepahe"},
        "wookafr": {"canonical_id": "wookafr"},
        "other": {"canonical_id": "other"},
    },
)
assert ordered == ["other", "wookafr", "1shows", "animepahe"], ordered

owner_batch = {
    "sourceRunId": "run-1",
    "sourceTriggerSha": "a" * 40,
    "groups": [
        {"groupId": "learning|x", "repairScope": "learning", "providers": ["wookafr"]},
        {"groupId": "transport|x", "repairScope": "transport", "providers": ["transport-brain"]},
        {"groupId": "route|x", "repairScope": "route-to-terminal", "providers": ["fast-owner"]},
        {"groupId": "candidate|x", "repairScope": "candidate-replay", "providers": ["remat-owner"]},
    ],
}
owner_census = {
    "runId": "run-1",
    "triggerSha": "a" * 40,
    "repairQueue": ["wookafr", "transport-brain", "fast-owner", "remat-owner"],
    "providers": [
        {"provider": "wookafr", "authorityAction": "KEEP_ROUTE_AUTHORITY"},
        {"provider": "transport-brain", "authorityAction": "KEEP_ROUTE_AUTHORITY"},
        {"provider": "fast-owner", "authorityAction": "KEEP_ROUTE_AUTHORITY"},
        {"provider": "remat-owner", "authorityAction": "KEEP_DIRECT"},
    ],
}
brain_owned, owner_authority = mod.brain_owned_current_repair_providers(
    owner_batch, owner_census
)
assert brain_owned == ["wookafr"], brain_owned
assert owner_authority == "current-census-causal-execution-plan"
owner_plan = mod.build_provider_execution_plan(owner_batch, owner_census)
transport_execution = next(
    row for row in owner_plan["executions"]
    if "transport-brain" in row.get("providers", [])
)
assert transport_execution["lane"] == "CORE_CLIENT_LEARNING", transport_execution
assert transport_execution["owner"] == "CORE_CLIENT_TRANSPORT", transport_execution

stale_owned, stale_authority = mod.brain_owned_current_repair_providers(
    {**owner_batch, "sourceTriggerSha": "b" * 40}, owner_census
)
assert stale_owned == [], stale_owned
assert stale_authority == "provider-execution-plan-stale-fail-closed"

fresh_rows, stale_rows = mod.current_handoff_rows(
    {
        "fresh-one": {
            "owner": "LEARN", "status": "pending",
            "sourceCensusRunId": "current-run", "sourceCensusSha": "a" * 40,
        },
        "same-digest-remat": {
            "owner": "LEARN", "status": "pending",
            "reason": "remat-candidate-unverified", "sourceLane": "REMAT_TEST",
            "sourceCensusRunId": "old-run", "sourceCensusSha": "b" * 40,
            "sourceProviderArtifactSha256": "c" * 64,
        },
        "drifted-remat": {
            "owner": "LEARN", "status": "pending",
            "reason": "remat-candidate-unverified", "sourceLane": "REMAT_TEST",
            "sourceCensusRunId": "old-run", "sourceCensusSha": "b" * 40,
            "sourceProviderArtifactSha256": "d" * 64,
        },
        "old-one": {
            "owner": "LEARN", "status": "pending",
            "sourceCensusRunId": "old-run", "sourceCensusSha": "b" * 40,
        },
        "legacy-one": {"owner": "LEARN", "status": "pending"},
    },
    {
        "runId": "current-run",
        "triggerSha": "a" * 40,
        "repairQueue": ["same-digest-remat", "drifted-remat"],
    },
    {
        "same-digest-remat": {"sha256": "c" * 64},
        "drifted-remat": {"sha256": "e" * 64},
    },
)
assert set(fresh_rows) == {"fresh-one", "same-digest-remat"}, fresh_rows
assert stale_rows == ["drifted-remat", "legacy-one", "old-one"], stale_rows

# Exact-census Fast handoff metadata is hypothesis ordering only and remains
# bound to current_handoff_rows; stale rows never reach the provider loop.
causal_current, causal_stale = mod.current_handoff_rows(
    {
        "causal-now": {
            "owner":"LEARN","status":"pending","reason":"brain-strategy-exhausted",
            "sourceCensusRunId":"current-run","sourceCensusSha":"a"*40,
            "preferredProfile":"media_response_shape_inference_v1",
            "preferredFailureClass":"media_extraction_gap",
            "preferredReason":"search_candidate_reached_successful_player_response_without_terminal_media",
        },
        "causal-stale": {
            "owner":"LEARN","status":"pending","reason":"brain-strategy-exhausted",
            "sourceCensusRunId":"old-run","sourceCensusSha":"b"*40,
            "preferredProfile":"media_response_shape_inference_v1",
            "preferredFailureClass":"media_extraction_gap",
        },
    },
    {"runId":"current-run","triggerSha":"a"*40,"repairQueue":["causal-now","causal-stale"]},
    {"causal-now":{"sha256":"c"*64},"causal-stale":{"sha256":"d"*64}},
)
assert causal_current["causal-now"]["preferredProfile"]=="media_response_shape_inference_v1"
assert causal_stale==["causal-stale"],causal_stale

# Census refresh cannot strand safe Fast player-script hypotheses when the
# exact originally published bytes are unchanged; changed bytes must fail closed.
fast_source_row={
    "owner":"LEARN","status":"pending","reason":"brain-strategy-exhausted",
    "sourceLane":"FAST_REPAIR","sourceCensusRunId":"86753",
    "sourceCensusSha":"b"*40,"lastRepairRunId":"86760",
    "sourceProviderArtifactSha256":"c"*64,
    "preferredProfile":"external_player_script_request_bootstrap_v1",
    "preferredFailureClass":"media_extraction_gap",
    "preferredReason":"player_html_has_unfetched_same_origin_script_resources",
    "publicationAllowed":False,
}
same_fast, stale_fast = mod.current_handoff_rows({
    "fast-same":fast_source_row,
    "fast-drift":{**fast_source_row,"sourceProviderArtifactSha256":"d"*64},
    "fast-missing-digest":{k:v for k,v in fast_source_row.items() if k!="sourceProviderArtifactSha256"},
    "fast-wrong-owner":{**fast_source_row,"owner":"FAST"},
    "fast-published":{**fast_source_row,"publicationAllowed":True},
    "fast-untracked":{**fast_source_row,"sourceCensusRunId":""},
    "fast-bad-run":{**fast_source_row,"lastRepairRunId":"not-run"},
    "fast-not-current":fast_source_row,
}, {"runId":"fresh-2","triggerSha":"a"*40,
    "repairQueue":["fast-same","fast-drift","fast-missing-digest",
                   "fast-published","fast-untracked","fast-bad-run"]},
 {"fast-same":{"sha256":"c"*64},"fast-drift":{"sha256":"c"*64},
  "fast-missing-digest":{"sha256":"c"*64},"fast-published":{"sha256":"c"*64},
  "fast-untracked":{"sha256":"c"*64},"fast-bad-run":{"sha256":"c"*64},
  "fast-not-current":{"sha256":"c"*64}})
assert set(same_fast)=={"fast-same"},(same_fast,stale_fast)
assert "fast-drift" in stale_fast and "fast-not-current" in stale_fast

# Once script resources were fetched successfully, the exact Fast handoff may
# not be demoted to the historical "fetch those scripts" frontier. This remains
# planning only, accepts ONE first attempt, and never exempts stale bytes from
# the implementation-fingerprint negative memory.
advanced={
    **fast_source_row,
    "preferredProfile":"player_response_continuation_v1",
    "preferredReason":"external_player_script_http_2xx_without_executed_continuation",
    "preferredSourceProfile":"external_player_script_request_bootstrap_v1",
    "preferredExternalScriptBootstrapTwoXxCount":8,
    "preferredPlayerContinuationRequestCount":0,
}
older={"profile":"external_player_script_request_bootstrap_v1",
       "failureClass":"media_extraction_gap"}
assert mod.preserve_exact_script_continuation_handoff(
    advanced,older,attempts_this_phase=0,staged_artifact_sha256="c"*64
)
for negative,old_profile,attempt_no,actual_sha in (
    (advanced,older,1,"c"*64),
    (advanced,older,0,"e"*64),
    (advanced,{"profile":"player_response_continuation_v1"},0,"c"*64),
    ({**advanced,"publicationAllowed":True},older,0,"c"*64),
    ({**advanced,"preferredExternalScriptBootstrapTwoXxCount":0},older,0,"c"*64),
    ({**advanced,"preferredPlayerContinuationRequestCount":1},older,0,"c"*64),
    ({**advanced,"preferredSourceProfile":"document_request_contract_mining_v6"},older,0,"c"*64),
    ({**advanced,"sourceCensusSha":""},older,0,"c"*64),
    ({**advanced,"preferredProfile":"https://unsafe.invalid"},older,0,"c"*64),
    ({**advanced,"proofAuthority":True},older,0,"c"*64),
):
    assert not mod.preserve_exact_script_continuation_handoff(
        negative,old_profile,attempts_this_phase=attempt_no,
        staged_artifact_sha256=actual_sha,
    ),negative

# The executed Fast reader reached same-origin script resources on the
# exact published parent. An older V2/session/response-shape negative must
# not silently replace the first real script-fetch successor. A stronger,
# independently executed continuation successor is allowed to supersede it.
fetch_handoff={
    **fast_source_row,
    "preferredSourceProfile":"adaptive_runtime_recovery",
    "preferredDeepestStage":"player",
    "preferredPlayerScriptResourceCount":80,
    "preferredPlayerScriptResourceDelta":80,
    "preferredPlayerScriptResourceOrigins":["cross_origin","same_origin"],
    "preferredSuccessfulPlayerResponseCount":80,
    "preferredExternalScriptBootstrapRequestCount":0,
    "preferredExternalScriptBootstrapTwoXxCount":0,
}
for old_method in (
    "document_request_contract_mining_v2",
    "media_response_shape_inference_v1",
    "provider_session_bootstrap_replay_v1",
):
    assert mod.preserve_exact_player_script_fetch_handoff(
        fetch_handoff,{"profile":old_method,"failureClass":"media_extraction_gap"},
        attempts_this_phase=0,staged_artifact_sha256="c"*64,
    ),old_method
historical={"profile":"document_request_contract_mining_v2"}
for invalid_handoff,previous,attempt_no,actual in (
    (fetch_handoff,historical,1,"c"*64),
    (fetch_handoff,historical,0,"e"*64),
    (fetch_handoff,{"profile":"player_response_continuation_v1"},0,"c"*64),
    ({**fetch_handoff,"publicationAllowed":True},historical,0,"c"*64),
    ({**fetch_handoff,"proofAuthority":True},historical,0,"c"*64),
    ({**fetch_handoff,"preferredDeepestStage":"search"},historical,0,"c"*64),
    ({**fetch_handoff,"preferredPlayerScriptResourceOrigins":["cross_origin"]},historical,0,"c"*64),
    ({**fetch_handoff,"preferredPlayerScriptResourceCount":0},historical,0,"c"*64),
    ({**fetch_handoff,"preferredPlayerScriptResourceDelta":0},historical,0,"c"*64),
    ({**fetch_handoff,"preferredSuccessfulPlayerResponseCount":0},historical,0,"c"*64),
    ({**fetch_handoff,"preferredExternalScriptBootstrapRequestCount":1},historical,0,"c"*64),
    ({**fetch_handoff,"preferredExternalScriptBootstrapTwoXxCount":1},historical,0,"c"*64),
    ({**fetch_handoff,"preferredExternalScriptBootstrapRequestCount":True},historical,0,"c"*64),
    ({**fetch_handoff,"preferredPlayerScriptResourceCount":1.5},historical,0,"c"*64),
    ({**fetch_handoff,"sourceCensusSha":"bad"},historical,0,"c"*64),
    ({**fetch_handoff,"preferredProfile":"untrusted-profile"},historical,0,"c"*64),
):
    assert not mod.preserve_exact_player_script_fetch_handoff(
        invalid_handoff,previous,attempts_this_phase=attempt_no,
        staged_artifact_sha256=actual,
    ),invalid_handoff

scope_info = {
    "wookafr": {"status": "no_streams"},
    "transport-brain": {"status": "no_streams"},
    "fast-owner": {"status": "no_streams"},
    "remat-owner": {"status": "no_streams"},
}
scope_stage = {key: {"canonical_id": key} for key in scope_info}
scope = mod.repair_learning_scope(
    ["fast-owner", "wookafr", "transport-brain", "remat-owner"],
    [],
    ["fast-owner"],
    brain_owned,
    scope_info,
    scope_stage,
)
# CORE_CLIENT_TRANSPORT keeps exclusive ownership until its differential completes;
# ordinary Brain Learning must not duplicate that provider in the same phase.
assert scope == ["fast-owner", "wookafr"], scope

explicit_scope = mod.repair_learning_scope(
    ["fast-owner", "wookafr", "transport-brain", "remat-owner"],
    ["remat-owner", "wookafr"],
    ["fast-owner"],
    brain_owned,
    scope_info,
    scope_stage,
)
assert explicit_scope == ["wookafr", "remat-owner"], explicit_scope


handoff_rows = {
    "exhausted-a": {
        "owner": "LEARN",
        "status": "pending",
        "reason": "brain-strategy-exhausted",
    },
    "unresolved-b": {
        "owner": "LEARN",
        "status": "pending",
        "reason": "brain-unresolved",
    },
    "resolved-c": {
        "owner": "LEARN",
        "status": "complete",
        "reason": "brain-strategy-exhausted",
    },
    "not-current": {
        "owner": "LEARN",
        "status": "pending",
        "reason": "brain-strategy-exhausted",
    },
}
handoff_exhausted = mod.exhausted_handoff_repair_providers(
    handoff_rows,
    {"exhausted-a", "unresolved-b", "resolved-c"},
    {
        "exhausted-a": {"status": "no_streams"},
        "unresolved-b": {"status": "no_streams"},
        "resolved-c": {"status": "healthy"},
        "not-current": {"status": "no_streams"},
    },
    {
        "exhausted-a": {"canonical_id": "exhausted-a"},
        "unresolved-b": {"canonical_id": "unresolved-b"},
        "resolved-c": {"canonical_id": "resolved-c"},
        "not-current": {"canonical_id": "not-current"},
    },
)
assert handoff_exhausted == ["exhausted-a"], handoff_exhausted

source = (ROOT / "scripts" / "run_brain_learning_queue.py").read_text(encoding="utf-8")
assert "authoritative_learning_order(" in source
assert "current census is the first Learning authority" in source
assert "fastRepairHandoffProviders" in source
assert "brain_owned_current_repair_providers(" in source
assert "build_provider_execution_plan(" in source
assert "repair_learning_scope(" in source
assert "brainOwnedCurrentRepairProviders" in source
assert "brainOwnedCurrentRepairAuthority" in source
assert "current_handoff_rows(" in source
assert "staleRepairHandoffProviders" in source
assert "exact-current-census-or-exact-remat-provider-digest" in source
assert "repairLearningScopeProviders" in source
assert "repairLearningDeferredPortfolioProviders" in source
assert "provider-repair-learn-handoff-v1.json" in source
assert "fastRepairExhaustedHandoffProviders" in source
assert "deferredRepairAuthorities" in source
assert "brain-strategy-exhausted" in source
assert "fastRepairHandoffMaxAttemptsPerProviderThisPhase" in source
assert "FIELD_BRAIN_HANDOFF_FAIR_SHARE" in source
assert "FIELD_BRAIN_HANDOFF_SLICE_EXHAUSTED" in source
assert "provider_deadline" in source
assert "min(" in source and "120" in source
assert "if fair_handoff and attempts_this_phase >= 1" in source

print("Brain Learning exhausted-Repair priority contract passed")
