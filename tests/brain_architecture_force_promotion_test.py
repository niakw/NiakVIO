#!/usr/bin/env python3
from __future__ import annotations

import json
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEARN = (ROOT / ".github/workflows/brain-learning-lab.yml").read_text(encoding="utf-8")
REPAIR = (ROOT / ".github/workflows/provider-recognition-repair-v6.yml").read_text(encoding="utf-8")
SELF = json.loads((ROOT / "engine_v2/config/brain-self-evolution.json").read_text(encoding="utf-8"))
POLICY = json.loads((ROOT / "engine_v2/config/brain-policy.json").read_text(encoding="utf-8"))

assert "architecture_force:" in LEARN
assert "steps.learning-slot.outputs.architecture_force == 'true'" in LEARN
assert "needs.experiment.outputs.architecture_force == 'true'" in LEARN
assert "brain_architecture_force_materializer.py" in LEARN
assert "brain-architecture-force.patch" in LEARN
assert "force_promotable=" in LEARN
assert "no-force-promotable-blueprint" in LEARN
assert "proposal_only=true" in LEARN
assert "Promote FORCE architecture directly on main" in LEARN
assert 'git push --force-with-lease=refs/heads/main:"$promotion_base" origin HEAD:main' in LEARN
assert "scripts/brain_force_rebase_guard.py" in LEARN
assert "FIELD_BRAIN_ARCH_FORCE_MAIN_PROMOTION neutral_rebase=true" in LEARN
assert 'promotion_base="$remote_main"' in LEARN
assert "git apply --check brain-learning-output/brain-architecture-force.patch" in LEARN
assert "FIELD_BRAIN_ARCH_FORCE_MAIN_PROMOTION" in LEARN
assert "mode=direct-main-no-pr" in LEARN
assert "FIELD_BRAIN_ARCH_FORCE_REPRESENTATIVE_REPLAY" in LEARN
assert 'gh workflow run provider-recognition-repair-v6.yml' in LEARN
assert '-f mode=force' in LEARN
assert 'preferred_profile="$preferred_profile"' in LEARN
assert 'forcePreferredStrategy' in (ROOT / "scripts/brain_repair_runtime.py").read_text(encoding="utf-8")
assert 'NUVIO_BRAIN_FORCE_PREFERRED_PROFILE' in (ROOT / "scripts/run_provider_brain_repair.py").read_text(encoding="utf-8")
assert 'postExhaustionStrategyHint(' in (ROOT / "engine_v2/scripts/plan-repairs.mjs").read_text(encoding="utf-8")
assert "A generated Brain executor cannot be proven by a one-wave" in LEARN
assert 'brain_cmd.append("--architecture-force")' in (ROOT / "scripts/run_provider_repair_pipeline_v6.py").read_text(encoding="utf-8")
assert '-f target_provider="$representative"' in LEARN
assert "exactly one representative current repairQueue member" in LEARN
assert "needs.experiment.outputs.architecture_force != 'true' && (github.event_name == 'push' || github.event_name == 'workflow_dispatch')" in LEARN
assert 'gh pr merge "$PR_NUMBER"' not in LEARN
assert "mode=merge-after-green-pr-checks" not in LEARN
assert "architecture FORCE changed non-allowlisted paths" in LEARN
assert 'engine_v2/config/brain-self-evolution.json "${{ steps.materialize-architecture.outputs.force_promotable }}"' in LEARN
assert "if architecture_force and not has_executable:" in LEARN
assert "architecture_force=" in LEARN and "executable=" in LEARN
assert "architecture FORCE crossed provider/publication boundary" in LEARN
assert "const forceBlueprintCount=" in LEARN
assert "row.forcePromotionEligible === true" in LEARN
assert "count>0||forceBlueprintCount>0" in LEARN
assert "force_blueprint_count=" in LEARN
# Executable FORCE blueprints are architecture changes even when the ordinary
# policy/proposal counter is zero. Otherwise a valid generated executor is
# silently discarded before materialization/promotion.
assert "has_changes='+((count>0||forceBlueprintCount>0)?'true':'false')" in LEARN

assert "-f architecture_force=true" in REPAIR
assert "-f publish_proposal=false" in REPAIR
assert '-f target_provider="$force_oracle"' in REPAIR
assert 'select_force_oracle "$deferred_csv"' in REPAIR
assert '-f target_providers="$deferred_csv"' not in REPAIR
assert "FIELD_PROVIDER_BRAIN_FORCE_ARCH_DISPATCH" in REPAIR
# Exact single-provider FORCE must be scoped before any Qwen request.
assert "FORCE_TARGET_PROVIDER:" in LEARN and "FORCE_TARGET_PROVIDERS:" in LEARN
assert 'force_target="$FORCE_TARGET_PROVIDERS"' in LEARN
assert 'FORCE_TARGET="$force_target" node -e' in LEARN
assert '--target-provider "$force_target"' in LEARN
assert "targetProvider=t" in LEARN

force = SELF.get("forceArchitecture") or {}
assert force.get("enabled") is True
assert force.get("structuralMaterializationRequired") is True
assert force.get("requireExecutableDiff") is True
assert force.get("requireTargetedTests") is True
assert force.get("requireWorkflowGate") is True
assert force.get("providerPublicationAuthority") is False
assert force.get("productionProviderWritesAllowed") is False
assert "scripts/brain_meta_learning.py" in (SELF.get("structuralProposalSurfaces") or [])
assert "scripts/brain_architecture_force_materializer.py" in (SELF.get("structuralProposalSurfaces") or [])
assert "engine_v2/scripts/plan-repairs.mjs" in (SELF.get("structuralProposalSurfaces") or [])
generated = set((SELF.get("forceArchitecture") or {}).get("generatedEditAllowlist") or [])
assert "scripts/brain_meta_learning.py" in generated
assert "engine_v2/scripts/plan-repairs.mjs" in generated
assert "scripts/brain_layers/*" in generated
assert ".github/workflows/brain-learning-lab.yml" not in generated
assert ".github/workflows/provider-recognition-repair-v6.yml" not in generated
assert "engine_v2/config/brain-policy.json" not in generated

lab = POLICY.get("learningLab") or {}
promotion = lab.get("forceArchitecturePromotion") or {}
assert promotion.get("enabled") is True
assert promotion.get("requireExecutableDiff") is True
assert promotion.get("allowNewFailureFamilies") is True
assert promotion.get("allowNewArchitectureLayers") is True
assert promotion.get("providerPublicationAuthority") is False
assert promotion.get("productionProviderWritesAllowed") is False

# Neutral evidence-only main movement may be rebased and revalidated; any
# provider/global code drift remains fail-closed and forces a fresh FORCE run.
GUARD=ROOT/"scripts"/"brain_force_rebase_guard.py"
spec=importlib.util.spec_from_file_location("brain_force_rebase_guard",GUARD)
assert spec and spec.loader
guard=importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)
neutral=guard.classify(
    ROOT,"a"*40,"b"*40,
    drift_fn=lambda *_args: (["automation/provider-census-status.json","PROVIDER_CENSUS_STATUS.md"],set()),
)
assert neutral["safe"] is True and neutral["reason"]=="neutral-only",neutral
provider=guard.classify(
    ROOT,"a"*40,"b"*40,
    drift_fn=lambda *_args: ([],{"moviebox"}),
)
assert provider["safe"] is False and provider["reason"]=="provider-drift",provider
global_blocked=guard.classify(
    ROOT,"a"*40,"b"*40,
    drift_fn=lambda *_args: (_ for _ in ()).throw(ValueError("global/provider-wide drift since guidance source: scripts/brain_repair_runtime.py")),
)
assert global_blocked["safe"] is False and global_blocked["reason"]=="non-neutral-drift",global_blocked

# Historical FORCE 42411463034: provider-neutral main drift included the
# Brain planner and adaptive executor. A generated patch touching those files
# was non-rebasable even though the provider source-drift guard said neutral.
# Requeue on the current source instead of attempting an invalid git apply.
generated_patch = (
    "diff --git a/engine_v2/scripts/plan-repairs.mjs b/engine_v2/scripts/plan-repairs.mjs\n"
    "index 1111111..2222222 100644\n"
    "diff --git a/scripts/adaptive_runtime/runtime_repair.py b/scripts/adaptive_runtime/runtime_repair.py\n"
    "index 3333333..4444444 100644\n"
)
generated_paths = guard.patch_changed_paths(generated_patch)
assert generated_paths == {
    "engine_v2/scripts/plan-repairs.mjs",
    "scripts/adaptive_runtime/runtime_repair.py",
}
actual_neutral = [
    "PROVIDER_CENSUS_STATUS.md",
    "engine_v2/scripts/plan-repairs.mjs",
    "scripts/adaptive_runtime/runtime_repair.py",
]
overlap = guard.classify(
    ROOT, "a"*40, "b"*40,
    drift_fn=lambda *_args: (actual_neutral, set()),
    patch_paths=generated_paths,
)
assert overlap["safe"] is False and overlap["reason"]=="architecture-edit-overlap", overlap
assert overlap["overlapPaths"] == sorted(generated_paths), overlap
assert '--patch brain-learning-output/brain-architecture-force.patch' in LEARN

# Evidence-only updates must still rebase; generated code elsewhere remains
# protected independently of unrelated Brain/support-file drift.
unrelated = guard.classify(
    ROOT, "a"*40, "b"*40,
    drift_fn=lambda *_args: (
        ["automation/provider-census-status.json", "docs/QA.md"], set(),
    ),
    patch_paths=generated_paths,
)
assert unrelated["safe"] is True and unrelated["reason"]=="neutral-only", unrelated
for invalid_patch in (
    "",
    "diff --git a/safe.py b/other.py\n",
    'diff --git "a/quoted name.py" "b/quoted name.py"\n',
    "diff --git a/../escape.py b/../escape.py\n",
):
    try:
        guard.patch_changed_paths(invalid_patch)
    except ValueError:
        pass
    else:
        raise AssertionError("ambiguous/unsafe Brain patch was accepted")


# The preferred FORCE profile must cross the canonical and portfolio CLI
# as an explicit, scope-checked argument, not an unobserved ambient override.
# The final run report must retain that selection for exact-SHA verification.
REPAIR_WORKFLOW=(ROOT/".github/workflows/provider-recognition-repair-v6.yml").read_text(encoding="utf-8")
CANONICAL_PIPELINE=(ROOT/"scripts/run_provider_repair_pipeline_v6.py").read_text(encoding="utf-8")
PORTFOLIO=(ROOT/"scripts/run_provider_brain_repair.py").read_text(encoding="utf-8")
BRAIN_RUNTIME=(ROOT/"scripts/brain_repair_runtime.py").read_text(encoding="utf-8")
assert '--preferred-profile "$PREFERRED_BRAIN_PROFILE"' in REPAIR_WORKFLOW
assert '--force-preferred-profile' in CANONICAL_PIPELINE and 'args.preferred_profile' in CANONICAL_PIPELINE
assert '--force-preferred-profile' in PORTFOLIO and 'args.force_preferred_profile' in PORTFOLIO
assert 'forcePreferredRequested' in PORTFOLIO and 'forcePreferredSelected' in PORTFOLIO
assert 'forcePreferredRequested' in BRAIN_RUNTIME and 'forcePreferredSelected' in BRAIN_RUNTIME

# The workflow must package the actual generated runtime executor: a
# registry/planner-only patch is dead code and cannot be promoted.
assert "--export-patch brain-learning-output/brain-architecture-force.patch" in LEARN
assert "scripts/brain_oracles/catalogue_inline_episode_source.py" in generated
assert "scripts/brain_oracles/catalogue_inline_episode_source.py" in SELF["structuralProposalSurfaces"]
assert "tests/brain_llm_advisor_execution_test.py" in LEARN, (
    "FORCE replay must exercise planner exhaustion after a new strategy is installed"
)
assert LEARN.count("python tests/brain_llm_advisor_execution_test.py") >= 5, (
    "materialization, promotion and stale-rebase must run dynamic strategy convergence"
)

assert LEARN.count("python scripts/brain_force_applied_profile_guard.py --proposal") == 4
assert "scripts/adaptive_runtime/runtime_repair.py" in SELF["forceArchitecture"]["generatedEditAllowlist"]
assert "scripts/adaptive_runtime/runtime_recovery_generator.py" in SELF["forceArchitecture"]["generatedEditAllowlist"]
assert "scripts/adaptive_runtime/runtime_recovery_generator.py" in SELF["structuralProposalSurfaces"]

# Validate the guard on a structurally installed v3 and on real omission
# scenarios before any workflow consumes a FORCE artifact.
import sys
import tempfile
sys.path.insert(0, str(ROOT / "scripts"))
GUARD_APPLIED = ROOT / "scripts/brain_force_applied_profile_guard.py"
applied_spec = importlib.util.spec_from_file_location("brain_force_applied", GUARD_APPLIED)
assert applied_spec and applied_spec.loader
applied_guard = importlib.util.module_from_spec(applied_spec)
applied_spec.loader.exec_module(applied_guard)
with tempfile.TemporaryDirectory(prefix="brain-force-applied-") as temp:
    root = Path(temp)
    fixture = {
        "scripts/brain_repair_runtime.py": (
            'POST_EXHAUSTION_STRATEGY_PROFILES = {\n'
            '    "route_transition_graph_v2",\n'
            '    "route_transition_graph_v3",\n'
            '}\n'
        ),
        "engine_v2/scripts/plan-repairs.mjs": (
            'const POST_EXHAUSTION_STRATEGIES = {\n'
            '  route_proven_gap: [\n'
            '    { profile: "route_transition_graph_v2", method: "baseline" },\n'
            '    { profile: "route_transition_graph_v3", method: "new" },\n'
            '  ],\n'
            '};\n'
        ),
        "scripts/adaptive_runtime/runtime_repair.py": (
            'POST_EXHAUSTION_STRATEGY_PROFILES = {\n'
            '    "route_transition_graph_v2",\n'
            '    "route_transition_graph_v3",\n'
            '}\n'
            'if new_strategy_id == "route_transition_graph_v2":\n'
            '    choice = "old"\n'
            'elif new_strategy_id == "route_transition_graph_v3":\n'
            '    choice = "new"\n'
        ),
    }
    for relative, content in fixture.items():
        file = root / relative
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content, encoding="utf-8")
    plan = {"strategyBlueprints": [{
        "strategyId": "route_transition_graph_v3",
        "evolvesFromStrategyId": "route_transition_graph_v2",
        "requiresNewExecutableRepairProfile": True,
        "forcePromotionEligible": True,
    }]}
    report = {"strategyId": "route_transition_graph_v3",
              "editCount": 3, "changedFiles": list(fixture)}
    assert applied_guard.verify(plan, report, root=root) == "route_transition_graph_v3"
    try:
        applied_guard.verify(plan, {**report, "changedFiles": list(fixture)[:2]}, root=root)
    except ValueError as exc:
        assert "artifact lost generated runtime" in str(exc), exc
    else:
        raise AssertionError("incomplete FORCE artifact unexpectedly accepted")
    runtime = root / "scripts/adaptive_runtime/runtime_repair.py"
    runtime.write_text(
        fixture["scripts/adaptive_runtime/runtime_repair.py"].replace(
            '    "route_transition_graph_v3",\n', ""
        ),
        encoding="utf-8",
    )
    try:
        applied_guard.verify(plan, report, root=root)
    except ValueError as exc:
        assert "not selectable by adaptive runtime" in str(exc), exc
    else:
        raise AssertionError("unselectable FORCE strategy unexpectedly accepted")

# Existing-primitive evolution is a distinct FORCE artifact contract: exact
# generated bytes and exact path set are mandatory even though no new profile
# selector is installed.
import hashlib
with tempfile.TemporaryDirectory(prefix="brain-force-existing-primitive-") as temp:
    root = Path(temp)
    runtime_path = applied_guard.EXISTING_PRIMITIVE_RUNTIME_PATH
    test_path = applied_guard.EXISTING_PRIMITIVE_TEST_PATH
    runtime_source = (
        "PAYLOAD = '''function bootstrapPlayerPathIntent(path){return true}\n"
        "function bootstrapMediaIntent(url,body){if(true"
        "||bootstrapPlayerPathIntent(path))return true;}'''\n"
    )
    test_source = (
        'CALL = \'row["method"] == "GET" and row["redirect"] == "manual"\'\n'
        'COUNT = \'continuation_external_intent_player_path_rejected", 0) == 0\'\n'
    )
    for relative, content in {
        runtime_path: runtime_source,
        test_path: test_source,
    }.items():
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    plan = {"strategyBlueprints": [{
        "strategyId": "player_response_continuation_v1",
        "evolvesFromStrategyId": "player_response_continuation_v1",
        "providers": ["shuttletv"],
        "targetLayer": "brain",
        "requiresNewExecutableRepairProfile": False,
        "requiresExistingRepairPrimitiveEvolution": True,
        "primitiveCompilerContract": applied_guard.EXISTING_PRIMITIVE_COMPILER_CONTRACT,
        "forcePromotionEligible": True,
    }]}
    changed = [runtime_path, test_path]
    digests = {
        path: hashlib.sha256((root / path).read_bytes()).hexdigest()
        for path in changed
    }
    report = {
        "strategyId": "player_response_continuation_v1",
        "targetProvider": "shuttletv",
        "editCount": 3,
        "changedFiles": changed,
        "applied": True,
        "materializedSha256": digests,
        "existingRepairPrimitiveEvolution": True,
        "primitiveCompilerContract": applied_guard.EXISTING_PRIMITIVE_COMPILER_CONTRACT,
    }
    assert applied_guard.verify(plan, report, root=root) == "player_response_continuation_v1"
    try:
        applied_guard.verify(
            plan,
            {**report, "changedFiles": changed + ["scripts/brain_meta_learning.py"]},
            root=root,
        )
    except ValueError as exc:
        assert "unexpected paths" in str(exc), exc
    else:
        raise AssertionError("existing primitive FORCE accepted an extra path")

print("Brain architecture FORCE promotion workflow contract passed")

# FORCE proposal-only is a valid non-promotable outcome; executable diff
# requirements apply only when the materializer reports a real structural patch.
assert 'if [ "${{ steps.materialize-architecture.outputs.force_promotable }}" = "true" ]; then' in LEARN
assert 'FIELD_BRAIN_ARCH_FORCE_PROMOTION skipped=true reason=no-force-promotable-blueprint proposal_only=true' in LEARN
