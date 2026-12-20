#!/usr/bin/env bash
# Dispatch all remaining current Brain Learning cohorts in bounded rapid waves.
# This only schedules already-eligible providers. The causal gate remains the
# authority for eligibility and every child keeps its own execution gates.
set -euo pipefail

: "${GITHUB_REPOSITORY:?}"
: "${ELIGIBLE_CSV:?}"
RAPID_MAX_WAVES="${RAPID_MAX_WAVES:-6}"
PLAN="${RUNNER_TEMP:-/tmp}/fast-learning-family-dispatch.json"

exclude_csv="${RAPID_INITIAL_EXCLUDE_CSV:-}"
if [ -z "$exclude_csv" ] && [ -s "$PLAN" ]; then
  exclude_csv="$(python - "$PLAN" <<'PY'
import json
import sys
from pathlib import Path
plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
values = sorted({
    str(value).strip().lower()
    for value in plan.get("selectedProviders") or []
    if str(value).strip()
})
print(",".join(values))
PY
)"
fi

dispatched_waves=0
wave=2
while [ "$wave" -le "$RAPID_MAX_WAVES" ]; do
  EXCLUDE_CSV="$exclude_csv" \
  ELIGIBLE_CSV="$ELIGIBLE_CSV" \
  FORCE_MODE="${FORCE_MODE:-false}" \
  PUBLISH_PROPOSAL="${PUBLISH_PROPOSAL:-false}" \
  LEARNING_SELECTION="${LEARNING_SELECTION:-}" \
  MAX_COHORTS="${RAPID_COHORTS_PER_WAVE:-8}" \
  MAX_FAMILY_PROVIDERS="${MAX_FAMILY_PROVIDERS:-8}" \
  ISOLATE_UNVERIFIED="${ISOLATE_UNVERIFIED:-true}" \
  bash scripts/dispatch_learning_family_cohorts.sh

  new_csv="$(python - "$PLAN" "$exclude_csv" <<'PY'
import json
import sys
from pathlib import Path
plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
previous = {
    value.strip().lower()
    for value in sys.argv[2].split(",")
    if value.strip()
}
selected = sorted({
    str(value).strip().lower()
    for value in plan.get("selectedProviders") or []
    if str(value).strip()
})
new = [value for value in selected if value not in previous]
print(",".join(new))
PY
)"
  if [ -z "$new_csv" ]; then
    echo "FIELD_BRAIN_RAPID_LEARNING_STOP wave=$wave reason=no-new-cohorts dispatched_waves=$dispatched_waves"
    break
  fi
  exclude_csv="$(python - "$exclude_csv" "$new_csv" <<'PY'
import sys
values = {
    value.strip().lower()
    for raw in sys.argv[1:3]
    for value in raw.split(",")
    if value.strip()
}
print(",".join(sorted(values)))
PY
)"
  dispatched_waves=$((dispatched_waves + 1))
  echo "FIELD_BRAIN_RAPID_LEARNING_WAVE wave=$wave providers=$new_csv"
  wave=$((wave + 1))
done

excluded_count="$(printf '%s' "$exclude_csv" | tr ',' '\n' | sed '/^$/d' | wc -l | tr -d ' ')"
echo "FIELD_BRAIN_RAPID_LEARNING_COMPLETE waves=$dispatched_waves excluded=$excluded_count"
