#!/usr/bin/env bash
# Sourced by the late Fast stale-source branch. Decision ONLY: it can
# suppress an evidence-only rerun, never publish a stale candidate.
# The strict executable-byte and selected-census guard is its caller.
# Dynamic media variant completeness belongs to its separate Learning lane;
# WAF/Census refreshes must not turn variant debt into a repeated Fast trial.
fast_repair_target_scope_stable() {
  local source_ref="${1:-}" remote_ref="${2:-}" targets="${3:-}"
  if [[ ! "$source_ref" =~ ^[0-9a-f]{40}$ || ! "$remote_ref" =~ ^[0-9a-f]{40}$ || -z "$targets" ]]; then
    echo "FIELD_PROVIDER_FAST_REPAIR_STALE_TARGET_SCOPE valid=false action=requeue"
    return 1
  fi
  local causal_plan_jq causal_handoff_jq
  causal_plan_jq='($csv | split(",") | map(select(length > 0)) | unique | sort) as $targets | [ .groups[]? | ([.providers[]? as $p | select($targets | index($p)) | $p] | unique | sort) as $matched | select(($matched | length) > 0) | { groupId: (.groupId // ""), repairScope: (.repairScope // ""), capabilityStrategy: (.capabilityStrategy // ""), runtimeFamilySignature: (.runtimeFamilySignature // ""), causalIssueSignature: (.causalIssueSignature // ""), evidenceDepthSignature: (.evidenceDepthSignature // ""), transportSignature: (.transportSignature // ""), selectionAuthorities: ((.selectionAuthorities // []) | sort), targetProviders: $matched, dynamicVariantTargetProviders: ( [.dynamicVariantProviders[]? as $p | select($targets | index($p)) | $p] | unique | sort ) } ] | sort_by(.groupId) | map(del(.dynamicVariantTargetProviders))'
  causal_handoff_jq='($scope | split(",") | map(select(length > 0)) | unique) as $wanted | (.providers // {} | with_entries(select(.key as $p | $wanted | index($p))))'
  local old_plan new_plan old_handoff new_handoff
  old_plan="$(git show "$source_ref:automation/provider-repair-batch-plan-latest.json" 2>/dev/null | jq -c --arg csv "$targets" "$causal_plan_jq" || true)"
  new_plan="$(git show "$remote_ref:automation/provider-repair-batch-plan-latest.json" 2>/dev/null | jq -c --arg csv "$targets" "$causal_plan_jq" || true)"
  old_handoff="$(git show "$source_ref:automation/provider-repair-learn-handoff-v1.json" 2>/dev/null | jq -cS --arg scope "$targets" "$causal_handoff_jq" || true)"
  new_handoff="$(git show "$remote_ref:automation/provider-repair-learn-handoff-v1.json" 2>/dev/null | jq -cS --arg scope "$targets" "$causal_handoff_jq" || true)"
  if [[ -n "$old_plan" && "$old_plan" != "[]" && "$old_plan" == "$new_plan" &&
        -n "$old_handoff" && "$old_handoff" == "$new_handoff" ]]; then
    echo "FIELD_PROVIDER_FAST_REPAIR_STALE_TARGET_SCOPE selected=$targets plan_equal=true handoff_equal=true authority=negative-only"
    return 0
  fi
  echo "FIELD_PROVIDER_FAST_REPAIR_STALE_TARGET_SCOPE selected=$targets changed=true action=requeue"
  return 1
}
fast_repair_target_scope_stable "$@"
