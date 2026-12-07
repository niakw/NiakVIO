#!/usr/bin/env bash
# Choose one source-pinned architecture FORCE representative, never an entire cohort.
# Run from the repository root; caller captures stdout as a single provider ID.
set -euo pipefail

if [[ $# -ne 1 || -z ${1//[[:space:]]/} ]]; then
  echo "expected one nonempty provider cohort" >&2
  exit 2
fi
: "${RUNNER_TEMP:?RUNNER_TEMP is required}"
: "${GITHUB_RUN_ID:?GITHUB_RUN_ID is required}"

candidates="$1"
report="${RUNNER_TEMP}/force-architecture-oracle-${GITHUB_RUN_ID}.json"
args=(python scripts/plan_learning_family_dispatch.py
  --providers "$candidates"
  --batch-plan automation/provider-repair-batch-plan-latest.json
  --status automation/provider-census-status.json
  --max-cohorts 1 --max-family-providers 1
  --output "$report")
if [ -s "${RUNNER_TEMP}/brain-learning-latest.json" ]; then
  args+=(--learning-memory "${RUNNER_TEMP}/brain-learning-latest.json")
fi
"${args[@]}" >&2
jq -er '
  .cohorts
  | select(type == "array" and length == 1)
  | .[0]
  | select(.cohortProviderCount == 1)
  | select(.cohortProviders == [.provider] and .providerFilter == .provider)
  | .provider
  | select(type == "string" and test("^[a-z0-9][a-z0-9-]{0,95}$"))
' "$report"
