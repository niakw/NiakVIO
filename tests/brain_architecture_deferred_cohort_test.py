#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build_brain_architecture_proposal.py"

with tempfile.TemporaryDirectory(prefix="niakvio-arch-cohort-") as tmp:
    root = Path(tmp)
    state = root / "state.json"
    policy = root / "policy.json"
    self_config = root / "self.json"
    workflow = root / "workflow.yml"
    targeted = root / "targeted.json"
    queue_summary = root / "queue-summary.json"
    queue_state = root / "queue-state.json"
    batch_plan = root / "batch-plan.json"
    out_policy = root / "policy.proposed.json"
    summary = root / "summary.json"
    markdown = root / "summary.md"

    entries = []
    for provider in ("alpha", "beta"):
        for variant in range(4):
            entries.append({
                "providerId": provider,
                "failureClass": "chain_terminal_gap",
                "signature": "shared-terminal-signature",
                "profile": "adaptive_runtime_recovery",
                "experimentVariant": variant,
                "successes": 0,
                "failures": 1,
                "consecutiveFailures": 1,
            })
    entries.append({
        "providerId": "alpha",
        "failureClass": "chain_terminal_gap",
        "signature": "old-terminal-signature",
        "profile": "terminal_transition_graph_v1",
        "experimentVariant": 4,
        "experimentGeneration": 5,
        "successes": 0,
        "failures": 1,
        "consecutiveFailures": 1,
        "executionObserved": True,
    })
    entries.append({
        "providerId": "gamma",
        "failureClass": "content_identity_gap",
        "signature": "identity-terminal-composition",
        "profile": "identity_alias_search_traversal_v1",
        "experimentVariant": 4,
        "experimentGeneration": 2,
        "successes": 0,
        "failures": 1,
        "consecutiveFailures": 1,
        "executionObserved": True,
    })
    state.write_text(json.dumps({
        "unresolvedFailureCounts": {},
        "proposals": [],
        "experimentMemory": {"entries": entries},
    }), encoding="utf-8")
    allowed = [
        ".github/workflows/brain-learning-lab.yml",
        "engine_v2/config/brain-policy.json",
        "engine_v2/scripts/learning-lab.mjs",
        "engine_v2/src/repair-brain.mjs",
        "scripts/build_brain_architecture_proposal.py",
        "scripts/run_brain_learning_sandbox.py",
        "scripts/brain_repair_runtime.py",
        "scripts/run_brain_learning_queue.py",
        "tests/brain_*",
    ]
    policy.write_text(json.dumps({
        "learningLab": {
            "selfArchitectureAllowedTargets": allowed,
            "coreEvidenceAuthority": "hypothesis_only",
            "targetProvidersPerRun": "time_budgeted_queue",
            "retryPolicy": "deadline-driven",
            "clientSelection": "tv_desktop_mobile",
            "streamSampling": "all_returned_streams",
            "allStreamsSafetyCap": 40,
        }
    }), encoding="utf-8")
    self_config.write_text(json.dumps({
        "autoPatchAllowlist": {},
        "thresholds": {
            "repeatedUnknownFailures": 2,
            "repeatedProfileFailures": 2,
            "routeDiscoveryEmptyEvidence": 1,
        }
    }), encoding="utf-8")
    workflow.write_text(
        "run_brain_learning_queue.py\n"
        "--learning-queue-state\n"
        "publish-architecture-proposal:\n"
        "--stream-safety-cap 40\n",
        encoding="utf-8",
    )
    targeted.write_text(json.dumps({"providers": []}), encoding="utf-8")
    queue_summary.write_text(json.dumps({
        "processedProviderCount": 3,
        "deferredRepairProviders": ["alpha", "beta", "gamma"],
        "results": [
            {"provider": "alpha", "attempts": [{"attemptedMethods": ["alpha|shared-terminal-signature|g3|v4|adaptive_runtime_recovery,chain_terminal_extractor_v1"]}]},
            {"provider": "beta", "attempts": [{"attemptedMethods": ["beta|shared-terminal-signature|g3|v4|adaptive_runtime_recovery"]}]},
            {"provider": "gamma", "attempts": [{"attemptedMethods": ["gamma|identity-terminal-composition|g2|v4|identity_alias_search_traversal_v1"]}]},
        ],
    }), encoding="utf-8")
    queue_state.write_text(json.dumps({
        "remainingProviderCount": 3,
        "deferredRepairProviders": ["alpha", "beta", "gamma"],
    }), encoding="utf-8")

    batch_plan.write_text(json.dumps({
        "sourceRunId": "synthetic",
        "groups": [
            {
                "groupId": "terminal-extraction|html_scraper",
                "repairScope": "terminal-extraction",
                "capabilityStrategy": "html_scraper",
                "runtimeFamilies": ["family-a"],
                "dominantIssues": ["network_zero_result"],
                "providers": ["alpha"],
            },
            {
                "groupId": "transport|mixed_embed_resolver",
                "repairScope": "transport",
                "capabilityStrategy": "mixed_embed_resolver",
                "runtimeFamilies": ["family-b"],
                "dominantIssues": ["network_http_error"],
                "providers": ["beta"],
            },
            {
                "groupId": "harness-compatibility|html_scraper",
                "repairScope": "harness-compatibility",
                "capabilityStrategy": "html_scraper",
                "harnessTransportClasses": ["native-policy-reachable"],
                "providers": ["not-deferred"],
            },
            {
                "groupId": "learning|mixed_embed_resolver|identity",
                "repairScope": "learning",
                "capabilityStrategy": "mixed_embed_resolver",
                "runtimeFamilies": ["family-c"],
                "dominantIssues": ["content_identity_gap"],
                "providers": ["gamma"],
            },
        ],
    }), encoding="utf-8")

    completed = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--learning-state", str(state),
            "--policy", str(policy),
            "--self-config", str(self_config),
            "--workflow", str(workflow),
            "--targeted-lab", str(targeted),
            "--queue-summary", str(queue_summary),
            "--queue-state", str(queue_state),
            "--batch-plan", str(batch_plan),
            "--output-policy", str(out_policy),
            "--summary", str(summary),
            "--markdown", str(markdown),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
        timeout=20,
    )
    result = json.loads(summary.read_text(encoding="utf-8"))
    cohort = [
        row for row in result.get("proposals") or []
        if row.get("evolutionKind") == "repair_strategy_exhaustion_cohort"
    ]
    assert len(cohort) == 1, result
    row = cohort[0]
    assert row["priority"] == "critical", row
    assert row["evidence"]["deferredProviderCount"] == 3, row
    assert row["evidence"]["providers"] == ["alpha", "beta", "gamma"], row
    assert row["evidence"]["failureCohorts"]["chain_terminal_gap"] == ["alpha", "beta"], row
    assert row["evidence"]["failedProfileCohorts"]["adaptive_runtime_recovery"] == ["alpha", "beta"], row
    assert row["evidence"]["repeatedSignatureCount"] == 3, row
    assert "engine_v2/src/repair-brain.mjs" in row["targets"], row
    assert result["deferredRepairProviderCount"] == 3, result
    assert result["deferredRepairProviders"] == ["alpha", "beta", "gamma"], result
    assert "do not recycle the exhausted bounded g2..g5 family" in row["recommendation"].casefold(), row
    assert "requiresHumanMerge" in row and row["requiresHumanMerge"] is True, row
    blueprints = result["strategyBlueprints"]
    assert result["strategyBlueprintCount"] == 4, result
    assert {item["strategyId"] for item in blueprints} == {
        "terminal_transition_graph_v2",
        "transport_request_differential_v1",
        "representative_native_transport_alignment_v1",
        "identity_alias_search_traversal_v2",
    }, blueprints
    terminal = next(item for item in blueprints if item["strategyId"] == "terminal_transition_graph_v2")
    assert terminal["providers"] == ["alpha"], terminal
    assert "playback-verified media" in terminal["acceptanceProof"], terminal
    transport = next(item for item in blueprints if item["strategyId"] == "transport_request_differential_v1")
    assert transport["providers"] == ["beta"], transport
    assert "representative native TV/mobile" in transport["method"], transport
    assert "provider mutation only after harness mismatch excluded" in transport["acceptanceProof"], transport
    harness = next(item for item in blueprints if item["strategyId"] == "representative_native_transport_alignment_v1")
    assert harness["providers"] == ["not-deferred"], harness
    assert harness["harnessTransportClasses"] == ["native-policy-reachable"], harness
    assert "harnessTransportClass" in harness["method"], harness
    assert "not promoted to playback" in harness["acceptanceProof"][1], harness
    assert "native differential proof" in harness["reentryPolicy"], harness
    # v2 was subsequently installed and is now real executable Brain code.
    # Replay it first; a duplicate FORCE publication would waste LLM cycles.
    assert terminal["forcePromotionEligible"] is False, terminal
    assert terminal["requiresNewExecutableRepairProfile"] is False, terminal
    assert terminal["existingExecutableRepairProfile"] is True, terminal
    assert terminal["evolvesFromStrategyId"] == "terminal_transition_graph_v1", terminal
    assert terminal["targetLayer"] == "core", terminal
    assert transport["forcePromotionEligible"] is False, transport
    assert transport["requiresNewExecutableRepairProfile"] is False, transport
    assert transport["targetLayer"] == "network", transport
    assert harness["forcePromotionEligible"] is False, harness
    assert harness["targetLayer"] == "harness", harness
    assert terminal["forcePromotionReason"] == "already-installed-profile-replay-first", terminal
    assert harness["forcePromotionReason"] == "diagnostic-only-or-no-exhaustion-proof", harness
    identity = next(item for item in blueprints if item["strategyId"] == "identity_alias_search_traversal_v2")
    assert identity["providers"] == ["gamma"], identity
    assert identity["evolvesFromStrategyId"] == "identity_alias_search_traversal_v1", identity
    assert identity["repairScope"] == "content-identity", identity
    assert identity["failureClass"] == "content_identity_gap", identity
    assert identity["gapKind"] == "known_family_exhausted", identity
    assert identity["requiresNewExecutableRepairProfile"] is True, identity
    assert identity["forcePromotionEligible"] is True, identity
    assert identity["forcePromotionReason"] == "execution-observed-known-family-exhaustion", identity
    assert all(item["productionWritesAllowed"] is False for item in blueprints)
    assert all(item["requiresHumanMerge"] is True for item in blueprints)
    assert row["evidence"]["strategyBlueprints"] == blueprints, row



    # Explicit architecture FORCE may bridge the exact target into known-family
    # evolution before its ordinary deferred flag flips. It may not widen generic
    # deferred cohorts or bypass executed-negative evidence/current-plan membership.
    with tempfile.TemporaryDirectory() as force_td:
        force_td = Path(force_td)
        force_queue_summary = force_td / "queue-summary.json"
        force_queue_state = force_td / "queue-state.json"
        force_out_policy = force_td / "brain-policy.proposed.json"
        force_summary = force_td / "brain-architecture-proposal.json"
        force_markdown = force_td / "brain-architecture-proposal.md"
        force_queue_summary.write_text(json.dumps({
            "processedProviderCount": 3,
            "deferredRepairProviders": ["alpha", "beta"],
            "providers": [
                {"provider": "alpha", "attempts": []},
                {"provider": "beta", "attempts": []},
                {"provider": "gamma", "attempts": []},
            ],
        }), encoding="utf-8")
        force_queue_state.write_text(json.dumps({
            "remainingProviderCount": 1,
            "deferredRepairProviders": ["alpha", "beta"],
        }), encoding="utf-8")
        force_cmd = [
            sys.executable,
            str(SCRIPT),
            "--learning-state", str(state),
            "--policy", str(policy),
            "--self-config", str(self_config),
            "--workflow", str(workflow),
            "--targeted-lab", str(targeted),
            "--queue-summary", str(force_queue_summary),
            "--queue-state", str(force_queue_state),
            "--batch-plan", str(batch_plan),
            "--architecture-force",
            "--force-target-provider", "gamma",
            "--output-policy", str(force_out_policy),
            "--summary", str(force_summary),
            "--markdown", str(force_markdown),
        ]
        force_completed = subprocess.run(
            force_cmd,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=20,
        )
        assert force_completed.returncode == 0, (
            "architecture FORCE exact-target builder failed\n"
            f"stdout:\n{force_completed.stdout}\n"
            f"stderr:\n{force_completed.stderr}"
        )
        forced = json.loads(force_summary.read_text(encoding="utf-8"))
        assert forced["architectureForce"] is True, forced
        assert forced["architectureForceTarget"] == "gamma", forced
        assert forced["deferredRepairProviders"] == ["alpha", "beta"], forced
        assert "gamma" in forced["knownFamilyEscalationProviders"], forced
        forced_identity = next(
            item for item in forced["strategyBlueprints"]
            if item["strategyId"] == "identity_alias_search_traversal_v2"
        )
        assert forced_identity["providers"] == ["gamma"], forced_identity
        assert forced_identity["forcePromotionEligible"] is True, forced_identity

        missing = subprocess.run(
            [*force_cmd[:-6],
             "--architecture-force", "--force-target-provider", "ghost",
             "--output-policy", str(force_out_policy),
             "--summary", str(force_summary),
             "--markdown", str(force_markdown)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=20,
        )
        assert missing.returncode != 0, missing
        assert "absent from the exact current batch plan" in missing.stderr, missing.stderr

workflow_force_source = (ROOT / ".github" / "workflows" / "brain-learning-lab.yml").read_text(encoding="utf-8")
architecture_builder_step = workflow_force_source.split(
    "      - name: Materialize Brain self-architecture proposal", 1
)[1].split("      - name: Materialize executable Brain architecture FORCE patch", 1)[0]
assert "/tmp/current-learning-repair-batch-plan.json" in architecture_builder_step
assert "--architecture-force --force-target-provider" in architecture_builder_step
assert "architecture FORCE requires exactly one provider target" in architecture_builder_step

# A strategy already executed unsuccessfully for a provider cannot be recycled
# as a "new" architecture blueprint for that same provider.
spec = importlib.util.spec_from_file_location(
    "brain_architecture_builder",
    ROOT / "scripts" / "build_brain_architecture_proposal.py",
)
assert spec and spec.loader
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)
filtered = builder.build_strategy_blueprints(
    {
        "groups": [{
            "groupId": "terminal-extraction|html_scraper",
            "repairScope": "terminal-extraction",
            "capabilityStrategy": "html_scraper",
            "providers": ["alpha", "beta"],
        }]
    },
    {"alpha", "beta"},
    {"alpha": {"terminal_transition_graph_v1"}},
)
assert len(filtered) == 1, filtered
assert filtered[0]["strategyId"] == "terminal_transition_graph_v2", filtered
assert filtered[0]["evolvesFromStrategyId"] == "terminal_transition_graph_v1", filtered
assert filtered[0]["providers"] == ["alpha"], filtered
assert filtered[0]["existingExecutableRepairProfile"] is True, filtered
assert filtered[0]["forcePromotionEligible"] is False, filtered
assert filtered[0]["requiresNewExecutableRepairProfile"] is False, filtered
assert filtered[0]["forcePromotionReason"] == "already-installed-profile-replay-first", filtered
assert filtered[0]["targetLayer"] == "core", filtered
fully_exhausted = builder.build_strategy_blueprints(
    {
        "groups": [{
            "groupId": "terminal-extraction|html_scraper",
            "repairScope": "terminal-extraction",
            "capabilityStrategy": "html_scraper",
            "providers": ["alpha", "beta"],
        }]
    },
    {"alpha", "beta"},
    {
        "alpha": {"terminal_transition_graph_v1"},
        "beta": {"terminal_transition_graph_v1"},
    },
)
assert len(fully_exhausted) == 1, fully_exhausted
assert fully_exhausted[0]["strategyId"] == "terminal_transition_graph_v2", fully_exhausted
assert fully_exhausted[0]["providers"] == ["alpha", "beta"], fully_exhausted
assert fully_exhausted[0]["forcePromotionEligible"] is False, fully_exhausted
assert fully_exhausted[0]["existingExecutableRepairProfile"] is True, fully_exhausted

# Test BOTH states: if v2 does not exist, FORCE is truly required; if v2
# exists but real executed negative memory exhausts it, evolve to v3.
missing_v2 = builder.build_strategy_blueprints(
    {"groups": [{
        "groupId": "terminal-extraction|html_scraper",
        "repairScope": "terminal-extraction",
        "capabilityStrategy": "html_scraper",
        "providers": ["alpha", "beta"],
    }]},
    {"alpha", "beta"},
    {"alpha": {"terminal_transition_graph_v1"}, "beta": {"terminal_transition_graph_v1"}},
    existing_executable_profiles={"terminal_transition_graph_v1"},
)
assert missing_v2[0]["strategyId"] == "terminal_transition_graph_v2", missing_v2
assert missing_v2[0]["forcePromotionEligible"] is True, missing_v2
assert missing_v2[0]["requiresNewExecutableRepairProfile"] is True, missing_v2

# Future Brain-generated terminal_graph_vN profiles must not break this
# preflight. The newest installed executable must be replayed (never
# force-promoted twice), and only after every installed profile has an
# execution-observed negative may the Brain propose one genuinely new version.
installed_graphs = sorted(
    (
        p for p in builder.fully_installed_repair_profiles()
        if p.startswith("terminal_transition_graph_v")
        and p.removeprefix("terminal_transition_graph_v").isdecimal()
    ),
    key=lambda p: int(p.removeprefix("terminal_transition_graph_v")),
)
assert installed_graphs[:2] == [
    "terminal_transition_graph_v1", "terminal_transition_graph_v2"
], installed_graphs
current_graph = installed_graphs[-1]
prior_graphs = set(installed_graphs[:-1])
graph_group = {"groups": [{
    "groupId": "terminal-extraction|html_scraper",
    "repairScope": "terminal-extraction",
    "capabilityStrategy": "html_scraper",
    "providers": ["alpha", "beta"],
}]}
replay_installed = builder.build_strategy_blueprints(
    graph_group, {"alpha", "beta"},
    {"alpha": prior_graphs, "beta": prior_graphs},
)
assert len(replay_installed) == 1, replay_installed
assert replay_installed[0]["strategyId"] == current_graph, replay_installed
assert replay_installed[0]["existingExecutableRepairProfile"] is True, replay_installed
assert replay_installed[0]["forcePromotionEligible"] is False, replay_installed
assert replay_installed[0]["requiresNewExecutableRepairProfile"] is False, replay_installed
assert replay_installed[0]["forcePromotionReason"] == "already-installed-profile-replay-first", replay_installed

all_installed_executed_negatives = set(installed_graphs)
next_graph_version = int(current_graph.removeprefix("terminal_transition_graph_v")) + 1
next_graph_id = f"terminal_transition_graph_v{next_graph_version}"
needs_new_graph = builder.build_strategy_blueprints(
    graph_group, {"alpha", "beta"},
    {
        "alpha": all_installed_executed_negatives,
        "beta": all_installed_executed_negatives,
    },
)
assert len(needs_new_graph) == 1, needs_new_graph
assert needs_new_graph[0]["strategyId"] == next_graph_id, needs_new_graph
assert needs_new_graph[0]["evolvesFromStrategyId"] == current_graph, needs_new_graph
assert needs_new_graph[0]["existingExecutableRepairProfile"] is False, needs_new_graph
assert needs_new_graph[0]["forcePromotionEligible"] is True, needs_new_graph
assert needs_new_graph[0]["requiresNewExecutableRepairProfile"] is True, needs_new_graph


# A causally exercised latest mechanism may evolve even when an OLDER superseded
# implementation was inconclusive. Only an installed NEWER version may block
# evolution. This is the exact deadlock found on Shuttletv: v2 was exercised
# negatively while legacy v1 had no causal verdict.
media_rows = [{
    "providerId": "shuttletv",
    "failureClass": "media_extraction_gap",
    "profile": "document_request_contract_mining_v2",
    "executionObserved": True,
    "causalExerciseObserved": True,
    "lastOutcome": "exploration_progress_nonpublishable",
    "lastSeenAt": "2026-11-29T03:05:45+00:00",
    "generationAttemptObserved": False,
    "successes": 0,
    "failures": 1,
    "consecutiveFailures": 1,
}, {
    # Stale Repair memory can carry a higher static failure priority. It must
    # not steal architecture evolution from the current executed frontier.
    "providerId": "shuttletv",
    "failureClass": "content_identity_gap",
    "profile": "identity_alias_search_traversal_v1",
    "executionObserved": True,
    "causalExerciseObserved": True,
    "lastOutcome": "rejected",
    "successes": 0,
    "failures": 1,
    "consecutiveFailures": 1,
}]
media_v3 = builder.build_known_family_exhaustion_blueprints(
    media_rows,
    {},
    {"shuttletv"},
    existing_executable_profiles={
        "document_request_contract_mining_v1",
        "document_request_contract_mining_v2",
        "identity_alias_search_traversal_v1",
    },
)
assert len(media_v3) == 1, media_v3
assert media_v3[0]["strategyId"] == "document_request_contract_mining_v3", media_v3
assert media_v3[0]["evolvesFromStrategyId"] == "document_request_contract_mining_v2", media_v3
assert media_v3[0]["failureClass"] == "media_extraction_gap", media_v3
assert media_v3[0]["forcePromotionEligible"] is True, media_v3
assert media_v3[0]["requiresNewExecutableRepairProfile"] is True, media_v3

blocked_by_newer = builder.build_known_family_exhaustion_blueprints(
    media_rows,
    {},
    {"shuttletv"},
    existing_executable_profiles={
        "document_request_contract_mining_v1",
        "document_request_contract_mining_v2",
        "document_request_contract_mining_v3",
        "identity_alias_search_traversal_v1",
    },
)
assert blocked_by_newer == [], blocked_by_newer


# After three execution-negative children of the same request-contract method,
# Architecture must change method family instead of minting v6/v7... forever.
saturated_rows = list(media_rows)
for version, stamp in ((3, "2026-11-29T04:00:00+00:00"),
                       (4, "2026-11-29T05:00:00+00:00"),
                       (5, "2026-11-29T06:00:00+00:00")):
    saturated_rows.append({
        "providerId": "shuttletv",
        "failureClass": "media_extraction_gap",
        "profile": f"document_request_contract_mining_v{version}",
        "executionObserved": True,
        "causalExerciseObserved": True,
        "lastOutcome": "rejected",
        "lastObservedAt": stamp,
        "successes": 0,
        "failures": 1,
        "consecutiveFailures": 1,
    })

method_switch = builder.build_known_family_exhaustion_blueprints(
    saturated_rows,
    {},
    {"shuttletv"},
    existing_executable_profiles={
        "document_request_contract_mining_v1",
        "document_request_contract_mining_v2",
        "document_request_contract_mining_v3",
        "document_request_contract_mining_v4",
        "document_request_contract_mining_v5",
        # v6 may already have been materialized by an older run. The saturation
        # decision is based on executed children, so an untried v6 must not
        # force Architecture to keep the same method family.
        "document_request_contract_mining_v6",
        "identity_alias_search_traversal_v1",
    },
)
assert method_switch == [], method_switch
# The current document-request runtime already contained inline fetch/XHR/axios/ajax
# bootstrap parsing during v2-v5. Exhaustion alone must therefore stop vN minting,
# not invent the same mechanism under a new label.
resource_saturated_rows = [
    {
        **row,
        "networkExecutionSummary": {
            **(row.get("networkExecutionSummary") or {}),
            "deepestStage": "player",
            "playerScriptResourceCount": 2,
            "playerScriptResourceKinds": ["root_relative_url"],
            "playerScriptResourceRoles": ["chunk"],
            "playerScriptResourceLocations": ["src_attribute"],
            "playerScriptResourceOrigins": ["same_origin"],
        },
    }
    for row in saturated_rows
]
method_switch_with_evidence = builder.build_known_family_exhaustion_blueprints(
    resource_saturated_rows,
    {},
    {"shuttletv"},
    existing_executable_profiles={
        "document_request_contract_mining_v1",
        "document_request_contract_mining_v2",
        "document_request_contract_mining_v3",
        "document_request_contract_mining_v4",
        "document_request_contract_mining_v5",
        "document_request_contract_mining_v6",
        "identity_alias_search_traversal_v1",
    },
)
assert len(method_switch_with_evidence) == 1, method_switch_with_evidence
assert method_switch_with_evidence[0]["strategyId"] == "external_player_script_request_bootstrap_v1", method_switch_with_evidence
assert method_switch_with_evidence[0]["evolvesFromStrategyId"] == "document_request_contract_mining_v2", method_switch_with_evidence
assert method_switch_with_evidence[0]["methodFamilySaturated"] is True, method_switch_with_evidence
assert method_switch_with_evidence[0]["sameMethodExecutedChildCount"] == 3, method_switch_with_evidence
assert method_switch_with_evidence[0]["forcePromotionReason"] == "execution-observed-method-family-exhaustion", method_switch_with_evidence
assert "same-origin script" in method_switch_with_evidence[0]["method"], method_switch_with_evidence
assert method_switch_with_evidence[0]["strategyId"] != "document_request_contract_mining_v7", method_switch_with_evidence


# Real Shuttletv-shaped regression: a newer row may still be labelled
# search_gap even though its executed network delta crossed search -> player.
# Architecture must project that row onto media_extraction_gap before applying
# monotone recency, otherwise it masks the saturated v3/v4/v5 family and emits
# only a non-executable generic method_exhaustion proposal.
player_crossing_rows = [*saturated_rows, {
    "providerId": "shuttletv",
    "failureClass": "search_gap",
    "profile": "provider_origin_failover_v1",
    "executionObserved": True,
    "causalExerciseObserved": True,
    "lastOutcome": "rejected",
    "lastSeenAt": "2026-11-29T07:00:00+00:00",
    "generationAttemptObserved": False,
    "successes": 0,
    "failures": 1,
    "consecutiveFailures": 1,
    "lastExecutionEvidence": {
        "identityContradictionsBefore": 0,
        "identityContradictionsAfter": 0,
    },
    "networkExecutionSummary": {
        "providerRequestCount": 54,
        "successfulProviderRequestCount": 54,
        "networkFailureCount": 0,
        "statusBuckets": {"2xx": 54, "3xx": 0, "4xx": 0, "5xx": 0, "network": 0},
        "deepestStage": "player",
        "responseKinds": ["html", "json"],
    },
    "networkExecutionDelta": {
        "providerRequestDelta": 30,
        "successfulProviderRequestDelta": 30,
        "statusBucketDelta": {"2xx": 30, "3xx": 0, "4xx": 0, "5xx": 0, "network": 0},
        "parentDeepestStage": "search",
        "candidateDeepestStage": "player",
        "stageRankDelta": 3,
        "stageAdvanced": True,
    },
}]
crossing_switch = builder.build_known_family_exhaustion_blueprints(
    player_crossing_rows,
    {},
    {"shuttletv"},
    existing_executable_profiles={
        "document_request_contract_mining_v1",
        "document_request_contract_mining_v2",
        "document_request_contract_mining_v3",
        "document_request_contract_mining_v4",
        "document_request_contract_mining_v5",
        "document_request_contract_mining_v6",
        "provider_origin_failover_v1",
        "identity_alias_search_traversal_v1",
    },
)
assert crossing_switch == [], crossing_switch


# Real artefact shape: v3/v4/v5 reached player on the same parent; a newer
# transport replay reached only content_lookup, then an even newer fallback
# reached player while introducing wrong-content streams. Neither may regress
# the established identity-safe player frontier.
same_parent = "a" * 64
same_parent_saturated = [
    {
        **row,
        "parentArtifactSha256": same_parent,
        "networkExecutionSummary": {"deepestStage": "player"},
    }
    for row in saturated_rows
]
shallow_newer = {
    "providerId": "shuttletv",
    "failureClass": "search_gap",
    "profile": "transport_request_differential_v2",
    "executionObserved": True,
    "causalExerciseObserved": True,
    "lastOutcome": "rejected",
    "lastSeenAt": "2026-11-29T18:47:13+00:00",
    "generationAttemptObserved": False,
    "successes": 0,
    "failures": 1,
    "consecutiveFailures": 1,
    "parentArtifactSha256": same_parent,
    "lastExecutionEvidence": {
        "identityContradictionsBefore": 0,
        "identityContradictionsAfter": 0,
    },
    "networkExecutionSummary": {
        "deepestStage": "content_lookup",
        "providerRequestCount": 54,
        "successfulProviderRequestCount": 54,
        "statusBuckets": {"2xx": 54},
        "responseKinds": ["html", "json"],
    },
    "networkExecutionDelta": {
        "parentDeepestStage": "search",
        "candidateDeepestStage": "content_lookup",
        "stageAdvanced": True,
        "stageRankDelta": 1,
        "providerRequestDelta": 30,
        "successfulProviderRequestDelta": 30,
        "statusBucketDelta": {"2xx": 30},
    },
}
wrong_identity_newer = {
    **player_crossing_rows[-1],
    "lastSeenAt": "2026-11-29T18:53:55+00:00",
    "parentArtifactSha256": same_parent,
    "lastExecutionEvidence": {
        "identityContradictionsBefore": 0,
        "identityContradictionsAfter": 2,
        "streamsReturnedBefore": 0,
        "streamsReturnedAfter": 2,
        "streamsPlayableAfter": 0,
    },
}
real_frontier_switch = builder.build_known_family_exhaustion_blueprints(
    [*same_parent_saturated, shallow_newer, wrong_identity_newer],
    {},
    {"shuttletv"},
    existing_executable_profiles={
        "document_request_contract_mining_v1",
        "document_request_contract_mining_v2",
        "document_request_contract_mining_v3",
        "document_request_contract_mining_v4",
        "document_request_contract_mining_v5",
        "document_request_contract_mining_v6",
        "transport_request_differential_v2",
        "provider_origin_failover_v1",
        "identity_alias_search_traversal_v1",
    },
)
assert real_frontier_switch == [], real_frontier_switch

# A genuinely new parent resets the frontier: never transfer old player depth
# or its exhausted method budget across materially different provider bytes.
new_parent_shallow = {
    **shallow_newer,
    "parentArtifactSha256": "b" * 64,
    "lastSeenAt": "2026-11-29T18:55:00+00:00",
}
new_parent_result = builder.build_known_family_exhaustion_blueprints(
    [*same_parent_saturated, new_parent_shallow],
    {},
    {"shuttletv"},
    existing_executable_profiles={
        "document_request_contract_mining_v1",
        "document_request_contract_mining_v2",
        "document_request_contract_mining_v3",
        "document_request_contract_mining_v4",
        "document_request_contract_mining_v5",
        "document_request_contract_mining_v6",
        "transport_request_differential_v2",
        "identity_alias_search_traversal_v1",
    },
)
assert not any(
    row.get("strategyId") == "external_player_script_request_bootstrap_v1"
    for row in new_parent_result
), new_parent_result

# Once the distinct executor is installed, Architecture waits for its real
# representative replay; it must not create a second copy or reopen stale debt.
distinct_installed = builder.build_known_family_exhaustion_blueprints(
    saturated_rows,
    {},
    {"shuttletv"},
    existing_executable_profiles={
        "document_request_contract_mining_v1",
        "document_request_contract_mining_v2",
        "document_request_contract_mining_v3",
        "document_request_contract_mining_v4",
        "document_request_contract_mining_v5",
        "document_request_contract_mining_v6",
        "external_player_script_request_bootstrap_v1",
        "identity_alias_search_traversal_v1",
    },
)
assert distinct_installed == [], distinct_installed

# The same rule must remain monotonic if an older family has an executable
# negative: an untried v3 blocks media evolution, it must not reopen stale
# content-identity architecture debt.
assert all(
    row.get("failureClass") != "content_identity_gap"
    for row in blocked_by_newer
), blocked_by_newer

# Exact FORCE: installed external player-script bootstrap has now truly run
# and reached successful HTML player responses. Only then may Architecture
# synthesize a distinct response-continuation Bloc instead of numeric vN.
parent_sha = "a" * 64
external_negative = {
    "providerId": "shuttletv",
    "failureClass": "media_extraction_gap",
    "profile": "external_player_script_request_bootstrap_v1",
    "parentArtifactSha256": parent_sha,
    "executionObserved": True,
    "causalExerciseObserved": True,
    "lastOutcome": "exploration_progress_nonpublishable",
    "lastSeenAt": "2026-11-29T23:00:00+00:00",
    "successes": 0,
    "failures": 1,
    "consecutiveFailures": 1,
    "networkExecutionSummary": {
        "deepestStage": "player",
        "playerResponseKinds": ["html"],
        "successfulPlayerResponseCount": 18,
    },
    "lastExecutionEvidence": {
        "identityContradictionsBefore": 0,
        "identityContradictionsAfter": 0,
    },
}
same_parent_script_rows = [
    {**row, "parentArtifactSha256": parent_sha}
    for row in resource_saturated_rows
]
installed_with_external = {
    "document_request_contract_mining_v1",
    "document_request_contract_mining_v2",
    "document_request_contract_mining_v3",
    "document_request_contract_mining_v4",
    "document_request_contract_mining_v5",
    "document_request_contract_mining_v6",
    "external_player_script_request_bootstrap_v1",
}
response_continuation = builder.build_known_family_exhaustion_blueprints(
    [*same_parent_script_rows, external_negative],
    {}, {"shuttletv"},
    existing_executable_profiles=installed_with_external,
)
assert len(response_continuation) == 1, response_continuation
assert response_continuation[0]["strategyId"] == "player_response_continuation_v1", response_continuation
assert response_continuation[0]["evolvesFromStrategyId"] == "external_player_script_request_bootstrap_v1"
assert response_continuation[0]["forcePromotionEligible"] is True
assert "response" in response_continuation[0]["method"].casefold()
assert "execute untrusted page JavaScript" in response_continuation[0]["method"]
assert response_continuation[0]["productionWritesAllowed"] is False

# Never make a new proposal merely because the external strategy exists.
without_execution = builder.build_known_family_exhaustion_blueprints(
    same_parent_script_rows, {}, {"shuttletv"},
    existing_executable_profiles=installed_with_external,
)
assert without_execution == [], without_execution
without_html = builder.build_known_family_exhaustion_blueprints(
    [*same_parent_script_rows, {
        **external_negative,
        "networkExecutionSummary": {"deepestStage": "player", "playerResponseKinds": ["json"], "successfulPlayerResponseCount": 18},
    }], {}, {"shuttletv"},
    existing_executable_profiles=installed_with_external,
)
assert without_html == [], without_html
wrong_parent = builder.build_known_family_exhaustion_blueprints(
    [*same_parent_script_rows, {**external_negative, "parentArtifactSha256": "b" * 64}],
    {}, {"shuttletv"},
    existing_executable_profiles=installed_with_external,
)
assert wrong_parent == [], wrong_parent

# An external-script negative is not a license to mint a numeric v2. Its
# semantic successor is response continuation, and only exact-parent structural
# evidence may authorize that transition.
external_only = builder.build_known_family_exhaustion_blueprints(
    [external_negative], {}, {"shuttletv"},
    existing_executable_profiles=installed_with_external,
)
assert external_only == [], external_only
response_already_installed = builder.build_known_family_exhaustion_blueprints(
    [*same_parent_script_rows, external_negative], {}, {"shuttletv"},
    existing_executable_profiles={
        *installed_with_external, "player_response_continuation_v1",
    },
)
assert response_already_installed == [], response_already_installed

# Once the installed continuation Bloc has been executed on exact parent bytes,
# Architecture may evolve a proven sub-primitive in-place rather than minting
# player_response_continuation_v2.  The historical failureClass may still be
# search_gap; the sanitized player-stage counters own this narrower decision.
primitive_row = {
    "providerId": "shuttletv",
    "failureClass": "search_gap",
    "profile": "player_response_continuation_v1",
    "parentArtifactSha256": "c" * 64,
    "strategyImplementationFingerprint": "d" * 64,
    "executionObserved": True,
    "causalExerciseObserved": False,
    "lastOutcome": "exploration_progress_nonpublishable",
    "lastObservedRunId": 46498464045,
    "networkExecutionSummary": {
        "deepestStage": "player",
        "proofAuthority": False,
        "publicationAuthority": False,
        "playerContinuationExternalCodeAcceptedCount": 14,
        "playerContinuationExternalIntentRejectedCount": 24,
        "playerContinuationExternalIntentSensitiveRejectedCount": 0,
        "playerContinuationExternalIntentPlayerPathRejectedCount": 20,
        "playerContinuationExternalIntentOtherRejectedCount": 4,
        "playerContinuationExternalStaticCandidateAcceptedCount": 0,
        "playerContinuationExternalRowExtractedCount": 0,
        "playerContinuationExternalDocumentProducedCount": 0,
    },
}
primitive = builder.build_existing_repair_primitive_evolution_blueprints(
    {"entries": [primitive_row]}, {"shuttletv"}, primitive_installed=False,
)
assert len(primitive) == 1, primitive
assert primitive[0]["strategyId"] == "player_response_continuation_v1"
assert primitive[0]["evolvesFromStrategyId"] == "player_response_continuation_v1"
assert primitive[0]["requiresNewExecutableRepairProfile"] is False
assert primitive[0]["requiresExistingRepairPrimitiveEvolution"] is True
assert primitive[0]["primitiveCompilerContract"] == "bounded-player-path-intent-v1"
assert primitive[0]["forcePromotionEligible"] is True
assert primitive[0]["targetLayer"] == "brain"
assert primitive[0]["failureClass"] == "media_extraction_gap"
assert primitive[0]["causalEvidence"]["playerPathRejectedCount"] == 20
assert primitive[0]["causalEvidence"]["intentRejectedCount"] == 24
assert primitive[0]["causalEvidence"]["playerPathSharePermille"] == 833
assert primitive[0]["providerPublicationAuthority"] is False

# The primitive is not authorized by a minority path signal, sensitive overlap,
# a stale/no-code observation, or a request row that already crossed the gate.
for unsafe_summary in (
    {**primitive_row["networkExecutionSummary"],
     "playerContinuationExternalIntentPlayerPathRejectedCount": 15,
     "playerContinuationExternalIntentOtherRejectedCount": 9},
    {**primitive_row["networkExecutionSummary"],
     "playerContinuationExternalIntentSensitiveRejectedCount": 1,
     "playerContinuationExternalIntentPlayerPathRejectedCount": 19},
    {**primitive_row["networkExecutionSummary"],
     "playerContinuationExternalCodeAcceptedCount": 0},
    {**primitive_row["networkExecutionSummary"],
     "playerContinuationExternalStaticCandidateAcceptedCount": 1},
):
    rejected = builder.build_existing_repair_primitive_evolution_blueprints(
        {"entries": [{**primitive_row, "networkExecutionSummary": unsafe_summary}]},
        {"shuttletv"}, primitive_installed=False,
    )
    assert rejected == [], rejected

unrelated_newer_profile = builder.build_existing_repair_primitive_evolution_blueprints(
    {"entries": [
        primitive_row,
        {
            **primitive_row,
            "profile": "runtime_response_salvage_v1",
            "lastObservedRunId": 46507316347,
            "networkExecutionSummary": {
                **primitive_row["networkExecutionSummary"],
                "playerContinuationExternalIntentRejectedCount": 0,
                "playerContinuationExternalIntentPlayerPathRejectedCount": 0,
                "playerContinuationExternalIntentOtherRejectedCount": 0,
            },
        },
    ]},
    {"shuttletv"}, primitive_installed=False,
)
assert len(unrelated_newer_profile) == 1, unrelated_newer_profile
assert unrelated_newer_profile[0]["sourceForceRunId"] == "46498464045"

newer_same_primitive = builder.build_existing_repair_primitive_evolution_blueprints(
    {"entries": [
        primitive_row,
        {
            **primitive_row,
            "lastObservedRunId": 46507316348,
            "networkExecutionSummary": {
                **primitive_row["networkExecutionSummary"],
                "playerContinuationExternalStaticCandidateAcceptedCount": 1,
            },
        },
    ]},
    {"shuttletv"}, primitive_installed=False,
)
assert newer_same_primitive == [], newer_same_primitive
assert builder.build_existing_repair_primitive_evolution_blueprints(
    {"entries": [primitive_row]}, {"shuttletv"}, primitive_installed=True,
) == []


workflow_source = (ROOT / ".github" / "workflows" / "brain-learning-lab.yml").read_text(encoding="utf-8")
architecture_job = workflow_source.split("  publish-architecture-proposal:", 1)[1].split("  continue-learning-slot:", 1)[0]
architecture_if = architecture_job.split("    needs:", 1)[0]
assert "if: needs.experiment.result == 'success'" in architecture_if, architecture_if
assert "github.event_name == 'push'" not in architecture_if, architecture_if
assert "github.event_name == 'schedule'" not in architecture_if, architecture_if
# Validation runs routinely; write surfaces remain separately gated.
assert "github.event_name == 'workflow_dispatch'" in architecture_job, architecture_job
assert "github.event.inputs.publish_proposal == 'true'" in architecture_job, architecture_job
assert "vars.NIAKVIO_ALLOW_BRAIN_PROPOSAL_PR == 'true'" in architecture_job, architecture_job
assert "needs.experiment.outputs.architecture_force != 'true'" in architecture_job, architecture_job
assert "needs.experiment.outputs.architecture_force == 'true'" in architecture_job, architecture_job

print("Brain architecture deferred repair cohort contract passed")
