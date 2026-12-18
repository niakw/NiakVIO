#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
workflow = (ROOT / ".github/workflows/provider-recognition-repair-v6.yml").read_text(encoding="utf-8")
learning = (ROOT / ".github/workflows/brain-learning-lab.yml").read_text(encoding="utf-8")

# Canonical Repair consumes prior Learning/LLM evidence and never starts a
# normal Learning child. Explicit FORCE may start only the guarded architecture
# FORCE lane when unresolved architecture debt remains.
persist = workflow.index("- name: Persist Repair census state")
persist_block = workflow[persist:]
assert "FIELD_PROVIDER_BRAIN_LEARNING_DEBT" in persist_block
assert "learning_dispatch=false owner=scheduled-learning-slot" in persist_block
force_dispatch = 'gh workflow run brain-learning-lab.yml'
assert force_dispatch in persist_block
force_block = persist_block[persist_block.index('if [ "$force_requested" = "1" ]'):]
assert force_dispatch in force_block
assert "-f architecture_force=true" in force_block
assert "-f publish_proposal=false" in force_block
assert '-f target_provider="$force_oracle"' in force_block
assert 'select_force_oracle "$deferred_csv"' in force_block
assert '-f target_providers="$deferred_csv"' not in force_block
assert "repairType" in persist_block
assert "architecture_gap" in persist_block
assert "providerId" in persist_block

# Explicit FORCE must recover missing route authority before runtime synthesis.
route_prereq = workflow.index("- name: Refresh missing route proof before external Force")
force_eval = workflow.index("- name: Evaluate isolated Brain LLM Force candidates")
canonical = workflow.index("- name: Run canonical recognition and correction only for unresolved providers")
assert route_prereq < force_eval < canonical
route_block = workflow[route_prereq:force_eval]
for required in (
    'status=="NO PROOF"',
    "scripts/recover_provider_routes_from_upstreams.py",
    ".github/scripts/brain_route_prerequisite_reuse.py",
    "FIELD_FORCE_ROUTE_PREREQUISITE_REUSE",
    "reason=filter-runtime-error",
    "--provider",
    "--apply",
    "provider-route-recognition-prerequisite-latest.json",
    "provider-overrides.json",
    "automation/provider-v3-static-knowledge.json",
    "data(recognition): persist pre-FORCE route proof",
    "data(recognition): persist pre-FORCE route candidates",
    "scripts/reconcile_provider_runtime_family_from_routes.py",
    "FIELD_FORCE_ROUTE_PREREQUISITE_CENSUS_DISPATCH",
    "gh workflow run temp-current-bytes-full-provider-census.yml",
    "FIELD_FORCE_ROUTE_PREREQUISITE_RESTART",
):
    assert required in route_block, required
assert "steps.route-prerequisite.outputs.restart_required != 'true'" in workflow
restart_step = workflow[
    workflow.index("- name: Restart explicit FORCE on current main after route prerequisite refresh"):
    workflow.index("- name: Import sanitized Brain Learning priors for canonical Repair")
]
for required in (
    "steps.route-prerequisite.outputs.restart_required == 'true'",
    "gh workflow run provider-recognition-repair-v6.yml",
    "--ref main",
    "-f mode=force",
    '-f target_provider="$target"',
    '-f preferred_profile="$preferred"',
    "FIELD_FORCE_ROUTE_RESTART_DISPATCH dispatched=true",
):
    assert required in restart_step, required
assert "target_providers=" not in restart_step
assert "steps.route-prerequisite.outputs.restart_required != 'true'" in workflow[
    workflow.index("- name: Enforce four-version floor on repair candidate"):
    workflow.index("- name: Verify only census symptoms were network re-probed")
]
assert "steps.route-prerequisite.outputs.restart_required != 'true'" in workflow[
    workflow.index("- name: Persist Repair census state"):
    workflow.index("- name: Verify explicitly requested Brain FORCE representative selection")
]
assert "steps.route-prerequisite.outputs.restart_required != 'true'" in workflow[
    workflow.index("- name: Verify explicitly requested Brain FORCE representative selection"):
]
assert "steps.route-prerequisite.outputs.attempted != 'true'" not in workflow
assert 'echo "restart_required=false" >> "$GITHUB_OUTPUT"' in route_block
assert 'echo "restart_required=true" >> "$GITHUB_OUTPUT"' in route_block
assert "action=continue-force-no-route-data" in route_block
assert "FIELD_FORCE_ROUTE_PREREQUISITE_CONCURRENT neutral=true" in route_block
assert 'if [ "$provider_drift_mode" != "none" ]; then' in route_block
assert '|| [ "$route_data_changed" = "true" ]' not in route_block
assert "git rebase --autostash origin/main" in route_block
assert "FIELD_FORCE_ROUTE_PREREQUISITE_REBASE neutral=true" in route_block
assert "route_data_preserved=true" in route_block
assert "concurrent-provider-drift-during-push" in route_block
assert "concurrent-main-never-stabilized" in route_block
assert "scripts/apply_brain_llm_force_mutations.py" not in route_block

# Explicit FORCE remains provider-local, isolated and current-byte gated.
for required in (
    "- name: Evaluate isolated Brain LLM Force candidates",
    "scripts/evaluate_brain_llm_force_candidates.py",
    "scripts/apply_brain_llm_force_mutations.py",
    "brain-llm-force-candidate-evaluation.json",
    "accepted-brain-llm-force-mutations.json",
    "materialize_provider_v3_one.py",
    "run_provider_retest.py",
    "FIELD_BRAIN_LLM_FORCE_REQUIREMENT",
    "FIELD_BRAIN_LLM_FORCE_ARTIFACT_COVERAGE",
    "FIELD_BRAIN_LLM_FORCE_ARTIFACT_PARTIAL",
    "action=evaluate-present-only",
    "External Brain Force artifact contains no executable mutation for explicit target cohort",
    "FIELD_BRAIN_LLM_FORCE_PARTIAL_ACCEPTANCE",
    "action=apply-winners-only",
    "reason=external-force-only",
    "coverage_complete=",
    "missing=${missing_csv:-none}",
    "FIELD_BRAIN_LLM_FORCE_CURRENT_BYTES",
    "reason=force-winner-persisted",
    "requireExternalForceMutations",
    "requireExternalBrainGuidance",
    "FIELD_FORCE_REPAIR_DIRECT_APPLY captured=true",
    "fix(force-repair): apply validated provider corrections + evidence",
):
    assert required in workflow, required

assert "one independently validated external Brain mutation per target" not in workflow
assert "External Brain Force artifact is incomplete for explicit target cohort" not in workflow
assert "REQUIRE_EXTERNAL_FORCE_MUTATIONS:" in workflow

assert "FIELD_PROVIDER_BRAIN_FORCE_DEBT" in persist_block
assert "learning_dispatch=true owner=force" in persist_block
assert "FIELD_PROVIDER_BRAIN_FORCE_ARCH_DISPATCH" in persist_block
assert "source=canonical-failure-fallback" in persist_block
assert 'canonical_repair_outcome" != "success"' in persist_block
assert "architecture_force_dispatched=0" in persist_block
assert "TARGET_PROVIDER:" in workflow
assert "FIELD_PROVIDER_BRAIN_FORCE_UNVISITED" in persist_block
assert "auto_resume=false reason=bounded-force-run" in persist_block
assert '-f mode=force' not in persist_block
assert "FIELD_PROVIDER_BRAIN_RESUME_MODE mode=repair" in persist_block

# Current evidence may be rebased only across provider-neutral drift.
assert "FIELD_REPAIR_CONCURRENT_PROVIDER_DRIFT" in persist_block
assert "FIELD_REPAIR_CANONICAL_LEDGER_REBASED_NEUTRAL" in persist_block
assert "FIELD_REPAIR_FRESH_CENSUS_DISPATCH" in persist_block

# Canonical guidance is always scoped to the requested Repair cohort before
# it can claim import priority. Unrelated external guidance must fall through to
# persistent Learning guidance instead of shadowing the target provider.
guidance_import = workflow[
    workflow.index("- name: Import sanitized Brain Learning priors for canonical Repair"):
    workflow.index("- name: Promote persisted local FORCE candidates for current-byte revalidation")
]
for required_scope in (
    "FIELD_CANONICAL_REPAIR_GUIDANCE_POLICY",
    "scripts/scope_brain_guidance_to_repair_cohort.py",
    '--providers "$canonical_guidance_targets"',
    "targetProviders",
    "FIELD_CANONICAL_REPAIR_EXTERNAL_LLM_GUIDANCE imported=false reason=empty-after-negative-memory-filter",
    "FIELD_CANONICAL_REPAIR_LLM_GUIDANCE imported=true source=niakvio-learning",
):
    assert required_scope in guidance_import, required_scope
assert guidance_import.count("scripts/scope_brain_guidance_to_repair_cohort.py") == 2, guidance_import

# External guidance is pinned/sanitized before Force can use it.
for required in (
    "niakvio-guidance-state.json",
    "external Brain guidance paging is incomplete",
    "FIELD_EXTERNAL_BRAIN_LLM_GUIDANCE_PIN verified=true",
    '--brain-llm-sha "$current_brain_sha"',
    "scripts/resolve_validated_brain_pin.py --sha-only",
    "external Brain guidance source SHA does not match canonical Repair trigger",
    "external Brain guidance Brain SHA does not match canonical Repair trigger",
    "Force guidance paging incomplete",
    "stale-brain-force-artifact",
    "Explicit Force requires mutations generated by the exact validated Brain gitlink",
):
    assert required in workflow, required

# The external FORCE candidate's isolated comparison MUST enforce actual
# decoder/identity fixtures, not only emitted URLs or optimistic stream counts.
# The evaluator's decoded_repair_gate is gated by this environment variable,
# so assert the flag belongs to the actual candidate evaluation step.
force_step = workflow[
    workflow.index("- name: Evaluate isolated Brain LLM Force candidates"):
    workflow.index("- name: Run canonical", workflow.index("- name: Evaluate isolated Brain LLM Force candidates"))
] if "- name: Run canonical" in workflow[workflow.index("- name: Evaluate isolated Brain LLM Force candidates"):] else workflow[
    workflow.index("- name: Evaluate isolated Brain LLM Force candidates"):
    workflow.index("- name: Enforce four-version floor on repair candidate")
]
assert "NIAKVIO_REQUIRE_DECODE_PROOF: '1'" in force_step
assert "python scripts/evaluate_brain_llm_force_candidates.py" in force_step
assert "scripts/materialize_provider_v3_one.py" in force_step
assert "accepted_count" in force_step

# A source-pinned FORCE candidate must not be discarded just because the
# Brain updated historical MEMORY.md after generation. The exception is
# Executable FORCE output is paired to one exact validated Brain revision.
# Older Brain outputs remain historical evidence and must be regenerated.
for required in (
    'if [ -z "$current_brain_sha" ] || [ "$artifact_brain_sha" != "$current_brain_sha" ]; then',
    "reason=stale-brain-force-artifact",
    "FIELD_BRAIN_LLM_FORCE_PIN exact=true",
    "validated_brain=$current_brain_sha",
):
    assert required in workflow, required
for forbidden in (
    "brain_runtime_compatible=false",
    "FIELD_BRAIN_LLM_FORCE_NONRUNTIME_DRIFT",
    'git merge-base --is-ancestor "$artifact_brain_sha" "$current_brain_sha"',
):
    assert forbidden not in workflow, forbidden

# Learning remains proposal/sandbox only and does not apply Force mutations.
assert "Open or refresh Brain architecture PR" in learning
assert "apply_brain_llm_force_mutations.py" not in learning


# Real 14 December recognition-repair #49182357203 failed during Maven
# dependency resolution (HTTP 429 at central maven-resources-plugin 3.3.1)
# before any provider mutation. This must remain an explicit environment
# failure, not be miscounted as a broken provider or ignored by a green CI.
# Retain a bounded 429-only retry and fail closed on all other Maven errors.
waf_maven = workflow[workflow.index("      - name: Install locked tooling"):workflow.index(
    "      - name: Prove one canonical Learn Force repair implementation"
)]
assert "cache: maven" in workflow
assert "cache-dependency-path: tools/waf-okhttp-probe/pom.xml" in workflow
assert 'npm ci --ignore-scripts --no-audit --no-fund' in waf_maven
assert "mvn -B -q -U -f tools/waf-okhttp-probe/pom.xml -DskipTests package" in waf_maven
assert "for attempt in 1 2 3; do" in waf_maven
assert "status code: 429" in waf_maven and "Too Many Requests" in waf_maven
assert "reason=non-429" in waf_maven
assert "reason=upstream-429 attempts=3" in waf_maven
assert "validation=unchanged" in waf_maven
assert "exit 1" in waf_maven
assert "exit 0" in waf_maven

print("provider Repair/FORCE scheduled-Learning ownership contract passed")


# A 16-provider Learning handoff must dispatch ONE canonical Repair V6 run.
# V6 intentionally serializes all attempts in one GitHub Actions concurrency
# group. Launching 16 workflow_dispatch calls cancels pending siblings, which
# previously caused 16 repair runs to degenerate to one provider at a time.
handoff = learning[
    learning.index("- name: Resume canonical Repair after push-triggered Learning"):
    learning.index("  publish-repair-proposal:")
]
assert 'if [ "${#repair_targets[@]}" -eq 1 ]; then' in handoff
assert handoff.count("gh workflow run provider-recognition-repair-v6.yml") == 3
assert 'for provider in "${repair_targets[@]}"; do' not in handoff
assert 'cohort=${#repair_targets[@]} scoped=false dispatched=1 mode=whole-repair-queue' in handoff
assert 'if [ -n "$targets_csv" ]; then' in handoff
assert 'repair_targets[0]' in handoff
assert 'group: provider-repair-main-v3' in workflow
assert 'cancel-in-progress: ${{ github.event_name == \'push\' }}' in workflow

# The FORCE publisher must distinguish exact SHA compiled Brain winners from
# green aggregate gates and from independent source-pinned external winners.
import sys
sys.path.insert(0, str(ROOT / 'scripts'))
from force_repair_direct_apply_guard import accepted_canonical, accepted_external, acceptance_source

sha = 'a' * 40
winner = {
    'experienceMemory': {'sourceSha': sha},
    'acceptedRepairCount': 1,
    'acceptedRepairs': [{'provider': 'test-family'}],
    'acceptedProgramCompiledProviders': ['test-family'],
}
assert accepted_canonical(winner, sha)
assert acceptance_source(winner, None, sha, '') == 'canonical'
for bad in (
    {**winner, 'acceptedRepairCount': 0, 'acceptedRepairs': []},
    {**winner, 'acceptedRepairCount': 1, 'acceptedRepairs': []},
    {**winner, 'acceptedProgramCompiledProviders': []},
    {**winner, 'acceptedRepairs': [{'provider':'other-family'}]},
    {**winner, 'experienceMemory': {'sourceSha': 'b'*40}},
    {**winner, 'acceptedRepairCount': 2, 'acceptedRepairs': [
        {'provider':'test-family'}, {'provider':'test-family'}]},
):
    assert not accepted_canonical(bad, sha), bad

external = {
    'currentSha': sha,
    'appliedProviderCount': 1,
    'appliedProviders': ['test-family'],
    'applied': [{'provider': 'test-family'}],
    'changedFiles': ['provider-overrides.json'],
    'publicationAuthority': False,
    'proofAuthority': False,
}
assert accepted_external(external, sha, 'test-family')
assert acceptance_source(None, external, sha, 'test-family') == 'external'
for bad in (
    {**external, 'currentSha': 'b'*40},
    {**external, 'appliedProviderCount': 0},
    {**external, 'appliedProviders': ['other-family']},
    {**external, 'applied': []},
    {**external, 'changedFiles': []},
    {**external, 'publicationAuthority': True},
):
    assert not accepted_external(bad, sha, 'test-family'), bad
assert acceptance_source(
    {'experienceMemory': {'sourceSha': sha}, 'acceptedRepairCount': 0,
     'acceptedRepairs': [], 'acceptedProgramCompiledProviders': []},
    None, sha, '',
) == 'none'
assert "FORCE_EXTERNAL_ACCEPTED: ${{ steps.force-mutations.outputs.accepted_csv || '' }}" in persist_block
assert 'python scripts/force_repair_direct_apply_guard.py' in persist_block
assert 'FIELD_FORCE_REPAIR_PUBLICATION_ELIGIBILITY source=$force_acceptance' in persist_block
assert '[ "$force_acceptance" = "canonical" ]' in persist_block
assert '[ "$force_acceptance" = "external" ]' in persist_block
assert 'force_eligible=0' in persist_block
assert 'if [ "$force_eligible" = "1" ]; then' in persist_block
assert '[ "$canonical_repair_outcome" = "skipped" ]' in persist_block

# Candidate-path classification lives in a tested script so the GitHub Actions
# run block stays below the repository safety budget and classifier failures
# propagate directly under set -e.
assert 'python scripts/force_repair_candidate_paths.py --base-sha "$GITHUB_SHA" >"$force_list"' in persist_block
assert 'mapfile -t force_paths < "$force_list"' in persist_block
assert 'python - >"$force_list" <<\'PY\'' not in persist_block
from force_repair_candidate_paths import classify_candidate_paths

candidate, evidence = classify_candidate_paths(
    ['provider-overrides.json', 'automation/provider-census-status.json',
     'health-report.json'],
    ['.brain-llm-static/', 'health-report.json',
     'tools/waf-okhttp-probe/target/waf-okhttp-probe.jar',
     'providers/test-family.js'],
)
assert candidate == ['provider-overrides.json', 'providers/test-family.js'], candidate
assert 'automation/provider-census-status.json' in evidence, evidence
assert 'health-report.json' in evidence, evidence
for tracked, untracked in (
    (['scripts/rogue-provider-change.py'], []),
    ([], ['rogue-build-output.bin']),
):
    try:
        classify_candidate_paths(tracked, untracked)
    except ValueError as exc:
        assert 'crossed direct-apply boundary' in str(exc)
    else:
        raise AssertionError((tracked, untracked))
