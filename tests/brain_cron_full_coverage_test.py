#!/usr/bin/env python3
from __future__ import annotations

# Harmless checkpoint: this test path intentionally triggers the isolated Brain learning lab.
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/brain-learning-lab.yml"
AVAILABILITY_WORKFLOW = ROOT / ".github/workflows/availability.yml"
DISCOVERY = ROOT / "scripts/discover_candidates.py"
APPLY = ROOT / "scripts/apply_provider_overrides.py"
GLOBAL_PRESENTATION = ROOT / "scripts/provider_patches/global_stream_presentation_v1.py"
GLOBAL_FACTS = ROOT / "scripts/provider_patches/global_stream_facts_v1.py"
READER_REPAIR = ROOT / "scripts/build_native_reader_brain_repair.py"
RUN_SANDBOX = ROOT / "scripts/run_brain_learning_sandbox.py"
LEARNING_QUEUE = ROOT / "scripts/run_brain_learning_queue.py"
MEMORY_PUBLISHER = ROOT / "scripts/publish_brain_learning_memory.sh"
QUICK_REPAIR = ROOT / "scripts/run_adaptive_quick_repair.py"
LEARNING_LAB = ROOT / "engine_v2/scripts/learning-lab.mjs"
OVERRIDES = ROOT / "provider-overrides.json"
CATALOG = ROOT / "provider_catalog.json"
MANIFEST = ROOT / "manifest.json"
PATCH_ROOT = ROOT / "scripts/provider_patches"


def norm(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def referenced_patch_scripts(config: dict) -> set[str]:
    output: set[str] = set()
    for profile in (config.get("patch_profiles") or {}).values():
        if isinstance(profile, dict) and profile.get("patch_script"):
            output.add(str(profile["patch_script"]))
    for provider in (config.get("provider_patches") or {}).values():
        if not isinstance(provider, dict):
            continue
        if provider.get("patch_script"):
            output.add(str(provider["patch_script"]))
        for value in provider.get("patch_scripts") or []:
            if str(value).strip():
                output.add(str(value))
    playback = config.get("playback_integrity_policy") or {}
    for key in ("global_discovery_hooks", "pre_media_discovery_hooks", "post_media_discovery_hooks"):
        for value in playback.get(key) or []:
            if str(value).strip():
                output.add(str(value))
    for policy_name in ("catalogue_resolution_policy", "media_enrichment_policy"):
        policy = config.get(policy_name) or {}
        if policy.get("global_discovery_hook"):
            output.add(str(policy["global_discovery_hook"]))
    return output


def main() -> int:
    workflow = WORKFLOW.read_text(encoding="utf-8")
    availability_workflow = AVAILABILITY_WORKFLOW.read_text(encoding="utf-8")
    discovery = DISCOVERY.read_text(encoding="utf-8")
    apply_source = APPLY.read_text(encoding="utf-8")
    presentation_source = GLOBAL_PRESENTATION.read_text(encoding="utf-8")
    facts_source = GLOBAL_FACTS.read_text(encoding="utf-8")
    sandbox_source = RUN_SANDBOX.read_text(encoding="utf-8")
    queue_source = LEARNING_QUEUE.read_text(encoding="utf-8")
    memory_publisher = MEMORY_PUBLISHER.read_text(encoding="utf-8")
    quick_source = QUICK_REPAIR.read_text(encoding="utf-8")
    learning_source = LEARNING_LAB.read_text(encoding="utf-8")
    overrides = json.loads(OVERRIDES.read_text(encoding="utf-8"))
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    # The Brain cron must always reconstruct the complete catalogue, including
    # disabled providers which still need repair/re-evaluation evidence.
    assert "schedule:" in workflow and "cron:" in workflow, "Brain learning cron disappeared"
    assert "python scripts/run_brain_learning_queue.py" in workflow, "canonical adaptive Learning queue disappeared"
    assert 'FAST_HANDOFF: ${{ steps.learning-slot.outputs.fast_handoff }}' in workflow
    assert 'FIELD_BRAIN_TARGETED_PREFLIGHT mode=fast-handoff scope=causal-safety' in workflow
    targeted_preflight = workflow.split('if [ "${FAST_HANDOFF:-false}" = "true" ]; then', 1)[1].split("          else", 1)[0]
    for required in (
        "brain_learning_published_parent_stage_test.py",
        "brain_learning_queue_experiment_ledger_test.py",
        "brain_causal_exercise_memory_test.py",
        "fast_learning_targeted_health_test.py",
        "provider_clean_reconstruction_contract_test.py",
    ):
        assert required in targeted_preflight, required
    assert "brain_cron_full_coverage_test.py" not in targeted_preflight, "targeted family hot path must not recurse through the global coverage suite"
    assert "python scripts/materialize_provider_base_v3_store.py" in workflow, "Learning sandbox must rematerialize the canonical common ProviderBase before reconstruction contracts"
    assert "python scripts/provider_base_store.py validate" in workflow, "Learning sandbox ProviderBase validation disappeared"
    assert "python scripts/select_brain_learning_target.py" not in workflow, "obsolete single-target selector is executing again"
    assert '--budget-minutes "${{ steps.learning-slot.outputs.budget_minutes }}"' in workflow, "Learning queue no longer consumes the bounded slot budget"
    assert 'default: "0"' in workflow and "slot_remaining_minutes:" in workflow, "normal one-hour/manual long-slot split disappeared"
    assert 'if [ "$budget" -gt 300 ]; then budget=300; fi' in workflow, "long Learning phases must stay below the GitHub-hosted 6h job cap"
    assert 'if [ "$fast_handoff" = "true" ] && { [ -n "$target_provider" ] || [ -n "$target_providers" ]; }; then' in workflow
    assert "budget=15" in workflow, "targeted Learning handoffs must use the bounded short slot"
    assert "continue-learning-slot:" in workflow, "persisted long Learning continuation job disappeared"
    assert "gh workflow run brain-learning-lab.yml" in workflow, "long Learning slot no longer self-dispatches its next persisted phase"
    assert "-f publish_proposal=true" in workflow, "normal long Learning phases must retain review-only proposal capability"
    assert "-f publish_proposal=false" in workflow, "FORCE continuation must suppress proposal publication"
    assert 'PUBLISH_PROPOSAL: ${{ inputs.publish_proposal || false }}' in workflow
    experiment_block = workflow[workflow.index("  experiment:"):workflow.index("\n  publish-learning:")]
    assert "timeout-minutes: 355" in experiment_block, (
        "Brain job timeout must cover a five-hour queue phase plus setup/finalization without crossing the hosted-runner limit"
    )
    assert "const missingCurrent=[...expected].filter(id=>!byId.has(id));" in workflow, "Learning clean reconstruction must require every current provider"
    assert "byId.size!==expected.size" not in workflow, "Learning must allow clean discovery candidates beyond the current catalogue"
    assert "' extra='+extraIds.length" in workflow, "Learning clean reconstruction must report discovery superset size"
    assert "--reserve-minutes 5" in workflow, "Learning finalization reserve disappeared"
    assert "--stream-safety-cap 40" in workflow, "Learning must allow full bounded variant coverage"
    assert 'timeout --signal=TERM --kill-after=30s "${hard_seconds}s" "${args[@]}"' in workflow, "Learning queue lost the outer hard process-tree deadline"
    assert "FIELD_BRAIN_QUEUE_HARD_TIMEOUT" in workflow, "Learning queue hard-timeout telemetry disappeared"
    for marker in (
        'start_new_session=(os.name == "posix")',
        "os.killpg(process.pid, signal.SIGTERM)",
        "os.killpg(process.pid, signal.SIGKILL)",
        "def terminate_process_group(",
    ):
        assert marker in queue_source, f"Learning subprocess tree deadline contract missing: {marker}"
    assert "TARGET_PROVIDER: ${{ inputs.target_provider || '' }}" in workflow, "manual provider override disappeared"
    assert 'args+=(--provider "$TARGET_PROVIDER")' in workflow, "manual provider override is not delegated to the canonical queue"
    assert "provider_dns_preflight.mjs" not in workflow, "DNS diagnostics belong to the daily domain observer, not Learning"
    assert "python scripts/discover_candidates.py --require-all-upstreams" in workflow
    assert "validate-stage-against-catalog.mjs --catalog provider_catalog.json --stage staging/candidates.json" in workflow
    assert "ref: main" in workflow, "scheduled Brain must run from trusted production main"
    assert "publish_proposal:" in workflow, "watchdog/manual proposal input disappeared"
    assert "publish-repair-proposal:" in workflow, "validated Brain PR job disappeared"
    assert ".github/triggers/brain-learning-reconstruction" in workflow, "explicit Brain reconstruction trigger disappeared"
    assert "github.event_name == 'push'" in workflow, "trigger-file Brain run disappeared"
    assert "brain-repair/proposal" in workflow, "single Brain repair PR branch disappeared"
    assert "publish-architecture-proposal:" in workflow, "Brain self-evolution PR job disappeared"
    assert "brain-architecture/proposal" in workflow, "dedicated Brain architecture PR branch disappeared"
    assert "scripts/build_brain_architecture_proposal.py" in workflow
    assert "engine_v2/config/brain-self-evolution.json" in workflow
    assert "brain-architecture-proposal.md" in workflow
    assert "--queue-summary brain-sandbox/health-output/learning-queue-summary.json" in workflow
    assert "--queue-state brain-sandbox/health-output/learning-queue-state.json" in workflow
    assert "--learning-queue-state brain-sandbox/health-output/learning-queue-state.json" in workflow
    # Scheduled Learning publishes sanitized memory through the ordinary
    # publish-learning dependency chain. The job is intentionally not gated by
    # an event-name expression; requiring a literal schedule condition would
    # reject the valid always-after-experiment architecture.
    publish_learning_header = workflow[
        workflow.index("  publish-learning:"):workflow.index("    steps:", workflow.index("  publish-learning:"))
    ]
    assert "if:" not in publish_learning_header, (
        "scheduled Learning must remain eligible to publish sanitized memory"
    )
    assert "github.event.inputs.publish_proposal == 'true'" in workflow
    repair_proposal_block = workflow[workflow.index("  publish-repair-proposal:"):workflow.index("\n  publish-architecture-proposal:")]
    assert "vars.NIAKVIO_ALLOW_BRAIN_PROPOSAL_PR == 'true'" in repair_proposal_block, "Brain repair PR lost explicit repo opt-in gate"
    assert "github.event_name == 'workflow_dispatch'" in repair_proposal_block
    assert "github.event.inputs.publish_proposal == 'true'" in repair_proposal_block
    assert "github.event_name == 'schedule'" not in repair_proposal_block
    assert "github.event_name == 'push'" not in repair_proposal_block
    architecture_proposal_block = workflow[workflow.index("  publish-architecture-proposal:"):workflow.index("\n  continue-learning-slot:")]
    assert "vars.NIAKVIO_ALLOW_BRAIN_PROPOSAL_PR == 'true'" in architecture_proposal_block, "Brain architecture PR lost explicit repo opt-in gate"
    assert "github.event_name == 'workflow_dispatch'" in architecture_proposal_block
    assert "github.event.inputs.publish_proposal == 'true'" in architecture_proposal_block
    assert "needs.experiment.outputs.architecture_force == 'true'" in architecture_proposal_block
    assert "if: needs.experiment.result == 'success'" in architecture_proposal_block, "routine Learning architecture validation must not be skipped"
    assert "github.event.inputs.publish_proposal == 'true'" in architecture_proposal_block, "review publication must remain explicit"
    assert "vars.NIAKVIO_ALLOW_BRAIN_PROPOSAL_PR == 'true'" in architecture_proposal_block, "architecture PR publication variable gate disappeared"
    assert "github.event_name == 'schedule'" not in architecture_proposal_block.split("    needs:", 1)[0]
    assert "github.event_name == 'push'" not in architecture_proposal_block.split("    needs:", 1)[0]
    assert "Import latest weekly FULL native Lab diagnostics into Learning memory" in workflow
    assert 'gh run list --workflow "$workflow" --event schedule --status completed' in workflow
    assert "merge_native_reader_backlog.py" in workflow
    assert "merge_native_reader_learning_failures.py" in workflow
    assert "native-tv-full-*" in workflow
    assert "native-mobile-android-full-*" in workflow
    assert "native-mobile-ios-full-*" in workflow
    assert "native-desktop-full-*-*" in workflow
    assert "gh workflow run native-mobile-android-reader.yml" not in workflow
    assert "gh workflow run native-mobile-ios-reader.yml" not in workflow
    assert "gh workflow run native-desktop-reader-acceptance.yml" not in workflow
    assert "brain-learning-watchdog:" in availability_workflow
    assert "brain-learning-lab.yml" in availability_workflow
    assert "publish_proposal=true" in availability_workflow
    assert 'ref: ${{ github.sha }}' in workflow, "Learning evidence checkout is not pinned to the event SHA"
    assert "- name: Assert exact Learning SHA" in workflow
    assert 'test "$(git rev-parse HEAD)" = "${GITHUB_SHA}"' in workflow
    assert "FIELD_BRAIN_LEARNING_SHA" in workflow
    assert "FIELD_BRAIN_TARGETED_BASELINE_PROFILE" in workflow
    assert 'deep["fallback_fixture_limit_per_category"]=0' in workflow
    assert 'deep["max_settings_profiles"]=1' in workflow
    assert 'deep["provider_timeout_ms"]=min(45000' in workflow
    assert 'deep["stream_probe_timeout_ms"]=min(10000' in workflow
    assert "niakvio-brain-learning-lab-v2" in workflow
    assert "niakvio-brain-learning-target-" in workflow
    assert "niakvio-brain-learning-force-" in workflow
    assert "inputs.architecture_force == true" in workflow
    assert "inputs.target_providers || inputs.target_provider" in workflow
    assert "niakvio-brain-learning-lab-${{ github.run_id }}" not in workflow
    assert "inputs.target_providers != '' || inputs.target_provider != ''" in workflow
    concurrency = workflow.split("\nconcurrency:\n", 1)[1].split("\n\njobs:\n", 1)[0]
    assert "inputs.architecture_force == true" in concurrency, "Architecture FORCE must retain its dedicated lane"
    assert "inputs.architecture_force != true" not in concurrency, "targeted dispatch must not cancel in-flight Learning"
    assert "cancel-in-progress: ${{ github.event_name == 'push' }}" in concurrency, "only stale push-triggered Learning may be cancelled"
    assert "group: niakvio-brain-learning-memory-publish" not in workflow, "GitHub concurrency coalesces pending family memory writers"
    assert "group: niakvio-brain-repair-proposal-publish" in workflow
    assert "niakvio-brain-architecture-proposal-publish" in workflow
    assert "niakvio-brain-architecture-validate-{0}" in workflow
    assert "- name: Assert proposal source SHA" in workflow
    assert "FIELD_BRAIN_PROPOSAL_SHA" in workflow
    assert "- name: Assert architecture proposal source SHA" in workflow
    assert "FIELD_BRAIN_ARCH_PROPOSAL_SHA" in workflow
    memory_publish = workflow.split("  publish-learning:", 1)[1].split("  publish-repair-proposal:", 1)[0]
    assert "bash scripts/publish_brain_learning_memory.sh" in memory_publish
    assert "concurrency:" not in memory_publish, "memory writers must use optimistic lease retries, not GitHub pending-run coalescing"
    assert 'tmp_branch="brain-learning-memory-$GITHUB_RUN_ID-$attempt"' in memory_publisher
    assert 'git switch --orphan "$tmp_branch"' in memory_publisher
    assert '--force-with-lease="$BRANCH:$expected_sha"' in memory_publisher
    assert 'FIELD_BRAIN_MEMORY_PUBLISH mode=orphan-memory-only files=4' in memory_publisher
    assert "engine_v2/learning/llm-guidance.json" in memory_publisher
    assert "engine_v2/learning/dispatch-ledger.json" in memory_publisher
    assert "provider_learning_dispatch_gate.py mark" in memory_publisher
    assert "FIELD_BRAIN_DISPATCH_LEDGER_MARK" in memory_publisher
    assert "LEARNING_DISPATCH_FINGERPRINT" in memory_publish
    assert "dispatch_fingerprint:" in workflow
    assert "brain-sandbox/brain-llm/guidance.json" in workflow
    assert "FIELD_BRAIN_MEMORY_PUBLISH skipped=stale" in memory_publisher
    assert "stale_source_receipt_only=true" in memory_publisher
    assert 'if [ -z "$dispatch_fingerprint" ]; then' in memory_publisher
    assert 'cp "$RUNNER_TEMP/brain-learning-existing.json" brain-learning-output/latest.json' in memory_publisher
    assert 'git show "refs/remotes/origin/$BRANCH:engine_v2/learning/latest.md" > brain-learning-output/latest.md' in memory_publisher
    assert 'cp "$RUNNER_TEMP/brain-learning-existing-guidance.json" brain-sandbox/brain-llm/guidance.json' in memory_publisher
    assert 'if [ "$stale_source_receipt_only" != "true" ]; then' in memory_publisher
    assert 'echo "receipt_published=true" >> "$GITHUB_OUTPUT"' in memory_publisher
    assert 'receipt_only=$stale_source_receipt_only' in memory_publisher
    assert "candidate_ms=" in memory_publisher and "existing_ms=" in memory_publisher
    assert 'for attempt in $(seq 1 "$MAX_ATTEMPTS")' in memory_publisher
    assert "retry=true" in memory_publisher
    assert "merge_brain_learning_latest_memory.py" in memory_publisher
    assert "FIELD_BRAIN_PR skipped=stale-source" in workflow
    assert "FIELD_BRAIN_ARCH_PR skipped=stale-source" in workflow
    assert 'git merge-base --is-ancestor "$GITHUB_SHA" "refs/remotes/origin/$BRANCH"' in workflow
    assert "20 * 60 * 60" in availability_workflow
    assert 'if [ "$((10#$HOUR))" -lt 4 ]' in availability_workflow

    # Scheduled Learning uses the same repair engine as normal Quick repair, but
    # the canonical queue owns provider scheduling, route recovery, retries,
    # rotating fixtures, multi-device Labs and cross-day resume.
    assert "import run_adaptive_quick_repair as quick" in sandbox_source
    assert "NUVIO_BRAIN_PLANNER_MODE" in quick_source
    assert 'return "learning" if mode == "learning" else "quick"' in quick_source
    assert "_base_matching_profiles" in sandbox_source
    assert "explorationShare" in sandbox_source
    assert "learningExplorationApplied" in sandbox_source
    assert "_restore_positive_skills" in sandbox_source
    assert 'return list(dict.fromkeys(kept))' in sandbox_source, "one repair pass may evaluate multiple compatible fix profiles"

    assert 'str(SCRIPTS / "run_brain_learning_sandbox.py")' in queue_source
    assert '"--max-rounds", "0"' in queue_source, "queue must let the sandbox explore until its global deadline"
    assert "while time.time() < work_deadline and not (" in queue_source, "provider repair loop is no longer deadline-driven"
    assert 'route_refresh.get("ok") is False' in queue_source, "provider-local refresh blocker no longer bounds the repair loop"
    assert "Prepare exact published parent stage for targeted Learning" in workflow
    assert "scripts/prepare_brain_learning_parent_stage.py" in workflow
    assert 'NIAKVIO_LEARNING_EXECUTION_STAGE' in workflow
    assert '--published-stage staging' in workflow
    assert '--reconstruction-stage staging-reconstruction' in workflow
    assert '--output-stage staging-learning' in workflow
    assert '--stage "${NIAKVIO_LEARNING_EXECUTION_STAGE:-staging-reconstruction}"' in workflow
    assert "brain_learning_published_parent_stage_test.py" in workflow
    assert "seen_experiment_identities" in queue_source, "Learning must stop repeating an exact exhausted experiment identity"
    assert "learning_attempt_identity(" in queue_source, "Learning anti-loop guard lost exact variant/generation/fingerprint identity"
    assert "FIELD_BRAIN_EXPERIMENT_REPEAT_GUARD" in queue_source, "Learning anti-loop stop telemetry disappeared"
    assert "retryProviders" in queue_source and "pendingProviders" in queue_source, "cross-day queue persistence disappeared"
    assert "interleave(" in queue_source, "retry work must not starve unseen providers"
    assert '"tv,desktop,mobile"' not in queue_source, "legacy per-command Lab CLI returned"
    assert "nuvio_client_lab_session.cjs" in queue_source, "Learning warm Lab session disappeared"
    assert "subprocess.Popen(" in queue_source, "Learning must keep one Lab process alive"
    assert '"clients": ["tv", "desktop", "mobile"]' in queue_source
    # Ordinary Learning stays at 12s. Only a source-pinned, provisional
    # Quick-vs-client differential may raise the bounded worker budget to 45s;
    # neither branch grants native playback or publication authority.
    assert "provider_timeout_ms: int = 12000" in queue_source
    assert '"provider_timeout_ms": provider_timeout_ms' in queue_source
    assert "max(12000, min(int(provider_timeout_ms), 45000))" in queue_source
    assert "provider_timeout_ms=45000" in queue_source
    assert '"retry_provider_timeouts": False' in queue_source
    assert '"max_settings_profiles": 1' in queue_source
    assert "learning_stream_probe_policy" in queue_source
    assert "requires_full_variant_probe" in queue_source
    assert '"probe_all_streams": probe_all_streams' in queue_source
    assert '"all_streams_safety_cap": stream_probe_cap if probe_all_streams else 40' in queue_source
    assert '"playback_timeout_ms": 5000' in queue_source
    assert 'summary["warmSession"] = True' in queue_source
    assert '"coreIsAuthoritative": False' in queue_source, "Core evidence must remain a hypothesis in Learning"
    assert "hiddenFailureProviders" in queue_source, "Core/Lab contradictions must be persisted"
    assert "routeEvidenceCount" in queue_source, "route discovery must emit evidence depth"
    assert 'str(SCRIPTS / "resolve_provider_hubs.py")' in queue_source
    assert 'str(SCRIPTS / "resolve_provider_hub_search_fallback.py")' in queue_source
    assert "needs_route_search" in queue_source, "route discovery must remain conditional per provider"
    assert "route_refresh_with_budget_scope(" in queue_source, "route discovery/refresh must stay inside the fair-share budget helper"
    assert "return route, refresh(stage, provider_deadline, provider_id)" in queue_source, "newly discovered routes must be reprojected inside the provider fair-share slice"
    assert "refresh_stage_routes(stage, work_deadline, provider_id)" not in queue_source, "route reprojection must not escape the provider fair-share deadline"

    policy_source = (ROOT / "engine_v2" / "config" / "brain-policy.json").read_text(encoding="utf-8")
    assert '"targetProvidersPerRun": "time_budgeted_queue"' in policy_source
    assert '"clientSelection": "tv_desktop_mobile_for_scheduled_learning"' in policy_source
    assert '"streamSampling": "all_returned_streams_with_safety_cap"' in policy_source
    assert '"retryPolicy": "continue_with_new_hypotheses_until_global_deadline_or_no_new_method"' in policy_source
    assert '"maxLearningGenerationsPerSignature": 5' in policy_source, "bounded multi-generation Learning evolution disappeared"
    assert '"maxRepairRounds"' not in policy_source, "obsolete one-round Learning limit returned"
    assert '"selfArchitectureAudit": true' in policy_source
    assert '"selfArchitectureChanges": "review_only_pr_normally; explicit_force_may_auto_promote_allowlisted_executable_diff_after_targeted_tests_and_required_ci"' in policy_source
    assert '"forceArchitecturePromotion"' in policy_source
    assert '"requireExecutableDiff": true' in policy_source
    assert '"providerPublicationAuthority": false' in policy_source

    # Learning memory and discovery capabilities remain shared and sanitized.
    assert 'state.get("learnedSkills")' in sandbox_source
    assert "mergeLearnedSkills(previous.learnedSkills, currentSkills)" in learning_source
    assert "yandex.com/search/?text=" in (ROOT / "scripts" / "resolve_provider_hubs.py").read_text(encoding="utf-8")
    assert "html.duckduckgo.com/html/?q=" in (ROOT / "scripts" / "resolve_provider_hubs.py").read_text(encoding="utf-8")
    assert "learnedSkills," in learning_source
    # Upstream JavaScript is discovery knowledge only. The old pipeline applied
    # overrides directly to downloaded upstream bytes; that would recreate the
    # legacy architecture we are deliberately migrating all 95 providers away from.
    assert "apply_overrides(provider_id, data)" not in discovery
    assert '"upstream_code_role": "knowledge-only"' in discovery
    assert '"upstream_code_executed": False' in discovery
    assert '"legacy_provider_js_executed_for_reconstruction": False' in discovery
    assert '"new-niakvio-clean-seed"' in discovery
    assert "build_clean_provider_seed(" in discovery
    assert "build_provider_data_model(" in discovery
    assert "compose_provider_bundle(" in discovery
    assert "compose_executable_seed(" in discovery
    assert "clean_provider_model(" in discovery
    assert "GLOBAL_STREAM_PRESENTATION" in apply_source
    assert '"scope": "global_stream_presentation"' in apply_source
    assert "GLOBAL_MEDIA_TYPE_RESOLUTION" in apply_source
    assert '"scope": "global_media_type_resolution"' in apply_source
    assert "global_media_type_resolution_v1.py" in apply_source

    # Stream facts/badges are a Core-wide contract. No provider-specific facts
    # adapter may be required for Purstream or any other provider.
    assert GLOBAL_FACTS.is_file()
    assert "NUVIO_GLOBAL_STREAM_FACTS_V1" in facts_source
    assert "FACTS_PATH" in presentation_source
    assert "global_stream_facts_v1.py" in presentation_source
    assert "_apply_facts(text, context)" in presentation_source
    assert not (PATCH_ROOT / "purstream_stream_facts_v1.py").exists()

    # Every patch/profile referenced by production configuration must physically
    # exist. This catches a skill being renamed/fixed without wiring the cron.
    scripts = referenced_patch_scripts(overrides)
    assert scripts, "no repair/discovery patch scripts configured"
    missing = sorted(path for path in scripts if not (ROOT / path).is_file())
    assert not missing, "configured patch scripts missing: " + ", ".join(missing)

    # Native-reader Brain hypotheses are also a real skill registry. Every mapped
    # skill must be supported by apply_skill and backed by a current module.
    reader = load_module(READER_REPAIR, "brain_cron_reader_repair")
    skills = sorted({skill for values in reader.HYPOTHESIS_SKILLS.values() for skill in values})
    assert skills, "native reader Brain exposes no repair skills"
    for skill in skills:
        expected = PATCH_ROOT / f"{skill}.py"
        assert expected.is_file(), f"native reader Brain skill is missing: {skill}"
    apply_skill_source = READER_REPAIR.read_text(encoding="utf-8")
    for skill in skills:
        assert skill in apply_skill_source, f"native reader Brain skill is not wired: {skill}"

    # provider_catalog is the authority. Every projected provider must be present
    # in its manifest order and every published general scraper must map back to a
    # canonical provider. This is the static all-provider coverage fence.
    providers = [row for row in catalog.get("providers") or [] if isinstance(row, dict)]
    catalog_ids = {norm(row.get("canonicalId")) for row in providers if norm(row.get("canonicalId"))}
    assert catalog_ids, "provider catalog is empty"
    general_order = {norm(value) for value in (catalog.get("manifestOrder") or {}).get("general") or [] if norm(value)}
    vf_order = {norm(value) for value in (catalog.get("manifestOrder") or {}).get("vf") or [] if norm(value)}
    projected_general = {
        norm(row.get("canonicalId")) for row in providers
        if norm(row.get("canonicalId")) and bool((row.get("projections") or {}).get("general"))
    }
    projected_vf = {
        norm(row.get("canonicalId")) for row in providers
        if norm(row.get("canonicalId")) and bool((row.get("projections") or {}).get("vf"))
    }
    assert "PROVIDER_LIFECYCLE_CATALOG_ORDER_V1" in (ROOT / "scripts" / "manage_provider_lifecycle.py").read_text(encoding="utf-8")
    assert projected_general == general_order, (
        "general provider projection/order mismatch",
        sorted(projected_general - general_order),
        sorted(general_order - projected_general),
    )
    assert projected_vf == vf_order, (
        "VF provider projection/order mismatch",
        sorted(projected_vf - vf_order),
        sorted(vf_order - projected_vf),
    )

    manifest_ids = {
        norm(row.get("id")) for row in manifest.get("scrapers") or []
        if isinstance(row, dict) and norm(row.get("id"))
    }
    assert manifest_ids == general_order, (
        "published manifest no longer covers the complete general provider projection",
        sorted(general_order - manifest_ids),
        sorted(manifest_ids - general_order),
    )

    # No native-reader observation may directly disable a provider. Reader repair
    # can only generate bounded candidates after cross-client confirmation.
    reader_source = READER_REPAIR.read_text(encoding="utf-8")
    assert '"nativeReaderFailureNeverDirectlyDisablesProvider": True' in reader_source
    assert '"anyHealthyClientPreventsGlobalDisable": True' in reader_source
    assert '"tvIsPrimaryRetentionSignal": True' in reader_source
    assert '"globalProviderDisableCandidates": 0' in reader_source

    print(
        "Brain cron full coverage tests passed "
        f"({len(catalog_ids)} providers, {len(scripts)} configured patch scripts, "
        f"{len(skills)} native reader Brain skills)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
