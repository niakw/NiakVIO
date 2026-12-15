#!/usr/bin/env bash
set -euo pipefail

: "${GITHUB_REPOSITORY:?}"
: "${GITHUB_SHA:?}"
: "${GITHUB_RUN_ID:?}"
: "${GITHUB_EVENT_NAME:?}"

git fetch --quiet origin main
remote_main="$(git rev-parse origin/main)"
if [ "$remote_main" = "$GITHUB_SHA" ]; then
  echo "FIELD_PROVIDER_FAST_REPAIR_EARLY_SOURCE current=true sha=$GITHUB_SHA"
  exit 0
fi

# Android TV corpus sampling does not change Fast Brain executable behavior.
# Keep native proof scoped to its own pinned client run, not a new Brain replay.
executable_paths=(
  scripts
  ':(exclude)scripts/run_native_corpus_tv_suite.sh'
  # Native-only generated instrumentation/navigation never changes the
  # executable Brain provider repair or published JS under test.
  ':(exclude)scripts/augment_native_corpus_request_contract.py'
  ':(exclude)scripts/native_player_diagnostics_codegen.py'
  ':(exclude)scripts/drain_native_frontend_phase.sh'
  ':(exclude)scripts/capture_native_device_frontend.sh'
  ':(exclude)scripts/watch_native_device_frontend.sh'
  ':(exclude)scripts/provider_learning_dispatch_gate.py'
  # Deterministic Qwen gap-fill is Learning-only; it does not change the
  # executable Fast Repair pipeline or the provider bytes being tested.
  ':(exclude)scripts/fill_brain_learning_guidance_gaps.py'
  ':(exclude)scripts/plan_learning_family_dispatch.py'
  ':(exclude)scripts/dispatch_learning_family_cohorts.sh'
  engine_v2
  providers
  provider-bases
  provider-overrides.json
  manifest.json
  vf/manifest.json
  no-anime/manifest.json
  vf-no-anime/manifest.json
  provider-v3-materialization.json
  automation/brain-repair-memory.json
  automation/brain-positive-program-memory.json
  automation/brain-repair-experience.json
  automation/provider-repair-batch-refined-latest.json
  automation/provider-repair-candidate-evidence.json
  provider-v3-quick-yield.json
  .github/workflows/provider-fast-repair.yml
)
base_executable_stable=false
if git merge-base --is-ancestor "$GITHUB_SHA" "$remote_main" \
   && git diff --quiet "$GITHUB_SHA" "$remote_main" -- "${executable_paths[@]}"; then
  base_executable_stable=true
fi

target_provider="${DISPATCH_PROVIDER:-}"
target_providers="${DISPATCH_PROVIDERS:-}"

# A regenerated global batch plan is census evidence, not executable code. For
# an exact targeted Fast run, requeue only when that target's causal family
# slice changed. Non-targeted runs remain fail-closed.
if [ "$base_executable_stable" = "true" ]; then
  if git diff --quiet "$GITHUB_SHA" "$remote_main" -- automation/provider-repair-batch-plan-latest.json; then
    echo "FIELD_PROVIDER_FAST_REPAIR_EARLY_SOURCE current=false executable_drift=false causal_plan_drift=false source=$GITHUB_SHA remote=$remote_main action=continue"
    exit 0
  fi

  early_targets="$target_providers"
  if [ -z "$early_targets" ] && [ -n "$target_provider" ]; then
    early_targets="$target_provider"
  fi
  if [ -z "$early_targets" ] && [ "$GITHUB_EVENT_NAME" = "push" ]; then
    early_targets="$(git show "$GITHUB_SHA:.github/triggers/provider-fast-repair.json" 2>/dev/null \
      | jq -r '[.targetProviders[]? | tostring | ascii_downcase | gsub("_"; "-")] | join(",")' \
      || true)"
  fi
  early_targets="$(printf '%s' "$early_targets" | tr '[:upper:]_' '[:lower:]-' | sed 's/[[:space:]]//g')"

  # Variant fanout debt belongs to independent Learning/coverage work,
  # not to Fast terminal-extraction execution. WAF/Census refreshes must
  # not requeue an unchanged zero-candidate Fast trial for that count alone.
  causal_plan_slice() {
    local ref="$1"
    git show "$ref:automation/provider-repair-batch-plan-latest.json" 2>/dev/null \
      | jq -c --arg csv "$early_targets" '
          ($csv | split(",") | map(select(length > 0)) | unique | sort) as $targets
          | [
              .groups[]?
              | ([.providers[]? as $p | select($targets | index($p)) | $p] | unique | sort) as $matched
              | select(($matched | length) > 0)
              | {
                  groupId: (.groupId // ""),
                  repairScope: (.repairScope // ""),
                  capabilityStrategy: (.capabilityStrategy // ""),
                  runtimeFamilySignature: (.runtimeFamilySignature // ""),
                  causalIssueSignature: (.causalIssueSignature // ""),
                  evidenceDepthSignature: (.evidenceDepthSignature // ""),
                  transportSignature: (.transportSignature // ""),
                  selectionAuthorities: ((.selectionAuthorities // []) | sort),
                  targetProviders: $matched,
                  dynamicVariantTargetProviders: (
                    [.dynamicVariantProviders[]? as $p | select($targets | index($p)) | $p]
                    | unique | sort
                  )
                }
            ]
          | sort_by(.groupId)
          | map(del(.dynamicVariantTargetProviders))
        ' 2>/dev/null
  }

  if [ -n "$early_targets" ]; then
    old_plan_slice="$(causal_plan_slice "$GITHUB_SHA" || true)"
    new_plan_slice="$(causal_plan_slice "$remote_main" || true)"
    if [ -n "$old_plan_slice" ] && [ "$old_plan_slice" = "$new_plan_slice" ]; then
      echo "FIELD_PROVIDER_FAST_REPAIR_EARLY_CAUSAL_PLAN targets=$early_targets changed=false authority=target-family-slice"
      echo "FIELD_PROVIDER_FAST_REPAIR_EARLY_SOURCE current=false executable_drift=false causal_plan_drift=false source=$GITHUB_SHA remote=$remote_main action=continue"
      exit 0
    fi
  fi
fi
waves="${DISPATCH_WAVES:-1}"
budget="${DISPATCH_BUDGET:-1200}"
rounds="${DISPATCH_MAX_ROUNDS:-3}"
publish="${DISPATCH_PUBLISH:-true}"
force="${DISPATCH_FORCE:-false}"
prior_fast_run_id="${DISPATCH_PRIOR_FAST_RUN_ID:-}"
source_kind="dispatch-inputs"

source_trigger_blob="$(git rev-parse "$GITHUB_SHA:.github/triggers/provider-fast-repair.json" 2>/dev/null || true)"
remote_trigger_blob="$(git rev-parse "origin/main:.github/triggers/provider-fast-repair.json" 2>/dev/null || true)"
if [ -n "$remote_trigger_blob" ] && { [ "$GITHUB_EVENT_NAME" = "push" ] || [ "$remote_trigger_blob" != "$source_trigger_blob" ]; }; then
  trigger="$RUNNER_TEMP/provider-fast-repair-early-trigger.json"
  git show "origin/main:.github/triggers/provider-fast-repair.json" > "$trigger"
  waves="$(jq -r '(.waves // 1) | tostring' "$trigger")"
  budget="$(jq -r '(.timeBudgetSeconds // 1200) | tostring' "$trigger")"
  rounds="$(jq -r '(.maxRoundsPerBatch // 3) | tostring' "$trigger")"
  publish="$(jq -r 'if .publishValidated == false then "false" else "true" end' "$trigger")"
  target_providers="$(jq -r '[.targetProviders[]? | tostring | ascii_downcase | gsub("_"; "-")] | join(",")' "$trigger")"
  force="$(jq -r 'if .architectureForce == true then "true" else "false" end' "$trigger")"
  prior_fast_run_id="$(jq -r '(.priorFastRunId // "") | tostring' "$trigger")"
  target_provider=""
  source_kind="remote-main-trigger"
fi

original_budget="$budget"
budget="$(python3 scripts/normalize_fast_repair_dispatch_budget.py "$budget")" || {
  echo "FIELD_PROVIDER_FAST_REPAIR_EARLY_REQUEUE_INVALID_BUDGET requested=$original_budget action=stop" >&2
  exit 2
}
if [[ "$budget" != "$original_budget" ]]; then
  echo "FIELD_PROVIDER_FAST_REPAIR_DISPATCH_BUDGET requested=$original_budget allowed=$budget rule=bounded-floor"
fi
args=(gh workflow run provider-fast-repair.yml
  --repo "$GITHUB_REPOSITORY" --ref main
  -f waves="$waves"
  -f time_budget_seconds="$budget"
  -f max_rounds_per_batch="$rounds"
  -f publish_validated="$publish"
  -f architecture_force="$force")
if [[ "$prior_fast_run_id" =~ ^[0-9]{6,20}$ ]]; then
  args+=(-f prior_fast_run_id="$prior_fast_run_id")
fi
if [ -n "$target_providers" ]; then
  args+=(-f target_providers="$target_providers")
elif [ -n "$target_provider" ]; then
  args+=(-f target_provider="$target_provider")
fi
"${args[@]}"
echo "FIELD_PROVIDER_FAST_REPAIR_EARLY_REQUEUE source=$GITHUB_SHA remote=$remote_main config=$source_kind providers=${target_providers:-${target_provider:-none}} waves=$waves budget=$budget rounds=$rounds prior_fast_run_id=${prior_fast_run_id:-none}"

# Requeue first, then self-cancel. This run has obsolete executable semantics.
if gh run cancel "$GITHUB_RUN_ID" --repo "$GITHUB_REPOSITORY"; then
  echo "FIELD_PROVIDER_FAST_REPAIR_EARLY_CANCEL run=$GITHUB_RUN_ID requested=true"
else
  echo "FIELD_PROVIDER_FAST_REPAIR_EARLY_CANCEL run=$GITHUB_RUN_ID requested=false reason=github-api-unavailable" >&2
  exit 1
fi
