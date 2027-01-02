#!/usr/bin/env bash
set -u

if [[ "${GITHUB_EVENT_NAME:-}" = "pull_request" ]]; then
  export NIAKVIO_PR_PROVIDER_LIMIT="${NIAKVIO_PR_PROVIDER_LIMIT:-8}"
fi

WORKSPACE="${GITHUB_WORKSPACE}"
NIAKVIO="${WORKSPACE}/niakvio"
MOBILE_ROOT="${WORKSPACE}/nuvio-mobile"
ANALYZER="${NIAKVIO}/scripts/analyze_native_corpus_collection.cjs"
READER_GATE="${NIAKVIO}/scripts/gate_native_reader_result.cjs"
COVERAGE_GATE="${NIAKVIO}/scripts/gate_native_reader_coverage.cjs"
SMOKE_GATE="${NIAKVIO}/scripts/gate_native_player_reached.cjs"
APP_SELECTION_GATE="${NIAKVIO}/scripts/gate_native_app_provider_selection.py"
RESTAGE="${NIAKVIO}/scripts/restage_native_corpus_client.py"
ACCEPTANCE_PREPARE="${NIAKVIO}/scripts/prepare_native_reader_acceptance.py"
INSTRUMENTER="${NIAKVIO}/scripts/instrument_native_client_evidence.py"
REPOSITORY_HTTP_INSTRUMENTER="${NIAKVIO}/scripts/instrument_native_repository_http_evidence.py"
REQUEST_CONTRACT="${NIAKVIO}/scripts/augment_native_corpus_request_contract.py"
PROVIDER_LOADING="${NIAKVIO}/scripts/augment_native_provider_loading_compat.py"
REPOSITORY_RESOLVER="${NIAKVIO}/scripts/resolve_native_repository.sh"
LAB_TRANSPORT="${NIAKVIO}/scripts/configure_native_android_lab_transport.py"
FRONTEND_CAPTURE="${NIAKVIO}/scripts/capture_native_device_frontend.sh"
FRONTEND_WATCHER="${NIAKVIO}/scripts/watch_native_device_frontend.sh"
EVIDENCE_ROOT="${WORKSPACE}/native-evidence/mobile"
TEST_SOURCE="${MOBILE_ROOT}/composeApp/src/androidDeviceTest/kotlin/com/nuvio/app/features/plugins/NiakvioNativeCorpusMobileTest.kt"
DEFAULT_FIXTURES=()
while IFS= read -r fixture; do
  [[ -n "$fixture" ]] && DEFAULT_FIXTURES+=("$fixture")
done < <(python3 "${NIAKVIO}/scripts/rotating_corpus.py" select --lane all --count-per-lane 1)
[[ ${#DEFAULT_FIXTURES[@]} -eq 3 ]] || { echo "rotating corpus must select movie/tv/anime" >&2; exit 2; }
TARGET_FIXTURE="${NIAKVIO_TARGET_FIXTURE:-}"
TARGET_FIXTURES="${NIAKVIO_TARGET_FIXTURES:-}"
TARGET_PROVIDER="${NIAKVIO_TARGET_PROVIDER:-declared-type}"
TARGET_MANIFEST="${NIAKVIO_TARGET_MANIFEST:-manifest.json}"
PLAYER_PROBES="${NIAKVIO_PLAYER_PROBES:-1}"
READER_ACCEPTANCE="${NIAKVIO_READER_ACCEPTANCE:-0}"
PRIMARY_FIXTURE="${NIAKVIO_PRIMARY_FIXTURE:-interstellar}"
PRIMARY_STREAM_SCOPE="${NIAKVIO_PRIMARY_STREAM_SCOPE:-all}"
REGRESSION_STREAM_SCOPE="${NIAKVIO_REGRESSION_STREAM_SCOPE:-all}"
SOURCE_SHA="${NIAKVIO_SOURCE_SHA:-$(git -C "$NIAKVIO" rev-parse HEAD)}"
SOURCE_REPOSITORY="${GITHUB_REPOSITORY:-niakw/NiakVIO}"
source "$REPOSITORY_RESOLVER"
resolve_native_repository mobile 10.0.2.2 18766 || exit $?
trap cleanup_native_repository EXIT
MANIFEST_URL="$NIAKVIO_RESOLVED_MANIFEST_URL"
ALLOW_LOCAL_MANIFEST="$NIAKVIO_RESOLVED_ALLOW_LOCAL"
PROVIDER_LOADING_URL_ARGS=()
if [[ "$ALLOW_LOCAL_MANIFEST" = "1" ]]; then PROVIDER_LOADING_URL_ARGS+=(--allow-local-lab-url); fi
CONFIGURED_ACCEPTANCE_PROVIDER_SCOPE="$(python3 - <<'PY' 2>/dev/null || true
import json
from pathlib import Path
path = Path(__import__('os').environ['GITHUB_WORKSPACE']) / 'niakvio/.github/triggers/nuvio-client-lab.json'
try:
    data = json.loads(path.read_text(encoding='utf-8'))
    print(str((data.get('native_reader_acceptance') or {}).get('provider_scope') or 'fixture'))
except Exception:
    print('fixture')
PY
)"
CONFIGURED_ACCEPTANCE_PROVIDER_SCOPE="${CONFIGURED_ACCEPTANCE_PROVIDER_SCOPE:-fixture}"
if [[ -n "$TARGET_FIXTURES" ]]; then
  FIXTURES=()
  for fixture in $TARGET_FIXTURES; do FIXTURES+=("$fixture"); done
elif [[ -n "$TARGET_FIXTURE" && "$TARGET_FIXTURE" != "all" ]]; then
  FIXTURES=("$TARGET_FIXTURE")
else
  FIXTURES=("${DEFAULT_FIXTURES[@]}")
fi
if [[ -z "$TARGET_FIXTURES" && ( -z "$TARGET_FIXTURE" || "$TARGET_FIXTURE" = "all" ) && "$READER_ACCEPTANCE" = "1" ]]; then
  while IFS= read -r mandatory_fixture; do
    [[ -z "$mandatory_fixture" ]] && continue
    present=false
    for existing_fixture in "${FIXTURES[@]}"; do
      if [[ "$existing_fixture" = "$mandatory_fixture" ]]; then present=true; break; fi
    done
    if [[ "$present" != "true" ]]; then FIXTURES+=("$mandatory_fixture"); fi
  done < <(python3 "${NIAKVIO}/scripts/native_regression_fixtures.py")
fi
SOFT_FAILURES=0
READER_FAILURES=0
PROVIDER_ARGS=()
if [[ -n "$TARGET_PROVIDER" && "$TARGET_PROVIDER" != "all" && "$TARGET_PROVIDER" != "fixture" ]]; then PROVIDER_ARGS=(--provider "$TARGET_PROVIDER"); fi

python3 "$LAB_TRANSPORT" "$MOBILE_ROOT/composeApp/src/androidDeviceTest/AndroidManifest.xml" || exit $?
python3 "$INSTRUMENTER" mobile "$MOBILE_ROOT" || exit $?
python3 "$REPOSITORY_HTTP_INSTRUMENTER" mobile "$MOBILE_ROOT" || exit $?
if [[ -n "${GITHUB_ENV:-}" ]]; then echo "NIAKVIO_BRAIN_NONBLOCKING=1" >> "$GITHUB_ENV"; fi

tasks=$("$MOBILE_ROOT/gradlew" -p "$MOBILE_ROOT" :composeApp:tasks --all -Pnuvio.android.distribution=full --console=plain --max-workers=1) || exit $?
MOBILE_TASK=$(printf '%s\n' "$tasks" | awk 'tolower($1) ~ /connected.*device.*test/ {print $1; exit}')
if [[ -z "${MOBILE_TASK:-}" ]]; then MOBILE_TASK=$(printf '%s\n' "$tasks" | awk 'tolower($1) ~ /device.*test/ && tolower($0) ~ /connected/ {print $1; exit}'); fi
if [[ -z "${MOBILE_TASK:-}" ]]; then echo "Unable to resolve NuvioMobile connected device-test task" >&2; exit 97; fi

# Cached AVDs can retain an older Nuvio debug APK signed by a different CI key.
# That is lab state, not product state: clear it before installing the exact candidate.
if adb shell pm path com.nuviodebug.com >/dev/null 2>&1; then
  echo "FIELD_NATIVE_MOBILE_APP_CLEANUP package=com.nuviodebug.com reason=cached_avd_signature_safety"
  adb uninstall com.nuviodebug.com >/dev/null 2>&1 || true
fi

"$MOBILE_ROOT/gradlew" -p "$MOBILE_ROOT" :androidApp:installFullDebug -Pnuvio.android.distribution=full --console=plain --max-workers=1 || exit $?
if ! adb shell pm path com.nuviodebug.com >/dev/null 2>&1; then
  echo "Official NuvioMobile debug application com.nuviodebug.com is not installed" >&2
  exit 98
fi
echo "FIELD_NATIVE_MOBILE_APP_INSTALLED package=com.nuviodebug.com variant=fullDebug"

mkdir -p "$EVIDENCE_ROOT"
echo "Resolved NuvioMobile task once for corpus suite: $MOBILE_TASK"
echo "FIELD_NATIVE_CORPUS_MOBILE_PROFILE fixtures=${#FIXTURES[@]} provider=${TARGET_PROVIDER:-all} configured_acceptance_provider_scope=$CONFIGURED_ACCEPTANCE_PROVIDER_SCOPE manifest=$TARGET_MANIFEST player_probes=$PLAYER_PROBES reader_outcome=observational reader_acceptance=$READER_ACCEPTANCE primary_stream_scope=$PRIMARY_STREAM_SCOPE regression_stream_scope=$REGRESSION_STREAM_SCOPE reuse_avd=true reuse_gradle_daemon=true live_logcat=true full_backend_evidence=true repository_http_evidence=true frontend_timeline=true official_repository_loading=true app_provider_selection=true local_manifest=$ALLOW_LOCAL_MANIFEST smoke_gate=player_reached pr_provider_limit=${NIAKVIO_PR_PROVIDER_LIMIT:-default}"

for fixture in "${FIXTURES[@]}"; do
  echo "===== MOBILE CORPUS FIXTURE: $fixture ====="
  STREAM_SCOPE="$REGRESSION_STREAM_SCOPE"
  if [[ "$fixture" = "$PRIMARY_FIXTURE" ]]; then STREAM_SCOPE="$PRIMARY_STREAM_SCOPE"; fi
  if [[ "$READER_ACCEPTANCE" = "1" ]]; then
    PROVIDER_SCOPE="$TARGET_PROVIDER"
    if [[ -z "$PROVIDER_SCOPE" || "$PROVIDER_SCOPE" = "fixture" ]]; then PROVIDER_SCOPE="$CONFIGURED_ACCEPTANCE_PROVIDER_SCOPE"; fi
    if [[ -z "$PROVIDER_SCOPE" ]]; then PROVIDER_SCOPE="fixture"; fi
    python3 "$ACCEPTANCE_PREPARE" mobile --fixture "$fixture" --workspace "$WORKSPACE" --provider "$PROVIDER_SCOPE" --streams "$STREAM_SCOPE" --manifest "$TARGET_MANIFEST" || { SOFT_FAILURES=$((SOFT_FAILURES+1)); continue; }
  else
    python3 "$RESTAGE" mobile --fixture "$fixture" --workspace "$WORKSPACE" "${PROVIDER_ARGS[@]}" --player-probes "$PLAYER_PROBES" --manifest "$TARGET_MANIFEST" || { SOFT_FAILURES=$((SOFT_FAILURES+1)); continue; }
  fi

  python3 "$REQUEST_CONTRACT" mobile --fixture "$fixture" --manifest "$TARGET_MANIFEST" --source "$TEST_SOURCE" || { SOFT_FAILURES=$((SOFT_FAILURES+1)); continue; }
  python3 "$PROVIDER_LOADING" mobile --manifest "$TARGET_MANIFEST" --manifest-url "$MANIFEST_URL" --source "$TEST_SOURCE" "${PROVIDER_LOADING_URL_ARGS[@]}" || { SOFT_FAILURES=$((SOFT_FAILURES+1)); continue; }

  FRONT_DIR="${EVIDENCE_ROOT}/${fixture}"
  FRONT_LOG="${WORKSPACE}/mobile-native-frontend-${fixture}.log"
  LOG="${WORKSPACE}/mobile-native-corpus-${fixture}.log"
  mkdir -p "$FRONT_DIR"
  rm -f "$FRONT_LOG" "$LOG"
  adb logcat -c || true
   # Direct O_APPEND sinks preserve exact sanitized log evidence while ensuring
   # child loggers cannot inherit emulator-runner stdout through an orphan tee.
   # Watchers read the same live log; stop/wait their owned PIDs before analysis.
  adb logcat -v brief -s NiakvioCorpus:I NiakvioEvidence:I '*:S' >> "$LOG" 2>&1 &
  LOGCAT_PID=$!
  ( tail -n +1 -F "$LOG" 2>/dev/null | grep --line-buffered -aE 'FIELD_NATIVE_MOBILE_RUNTIME_PROBE|FIELD_NATIVE_(CORPUS_BEGIN|CORPUS_END|RESULT|ERROR)' ) &
  MARKER_PID=$!
  bash "$FRONTEND_WATCHER" mobile "$FRONT_DIR" "$FRONTEND_CAPTURE" "$LOG" > "$FRONT_LOG" 2>&1 &
  WATCH_PID=$!

  RUNTIME_STATUS=0
  "$MOBILE_ROOT/gradlew" -p "$MOBILE_ROOT" ":composeApp:$MOBILE_TASK" -Pnuvio.android.distribution=full --console=plain --max-workers=1 || RUNTIME_STATUS=$?
  sleep 1
  # Gradle's terminal log can outrun synchronous screenshot collection. Only
# the real watcher receipt, never an inferred marker, satisfies this drain.
bash "$NIAKVIO/scripts/drain_native_frontend_phase.sh" mobile "$LOG" "$FRONT_LOG" "$WATCH_PID" 12
kill "$WATCH_PID" 2>/dev/null || true
  wait "$WATCH_PID" 2>/dev/null || true
  pkill -P "$MARKER_PID" 2>/dev/null || true
  kill "$MARKER_PID" 2>/dev/null || true
  kill "$LOGCAT_PID" 2>/dev/null || true
  wait "$LOGCAT_PID" 2>/dev/null || true

  echo "FIELD_NATIVE_EVIDENCE_INSTRUMENTED client=mobile" | tee -a "$LOG"
  cat "$FRONT_LOG" >> "$LOG" 2>/dev/null || true

  ANALYSIS_STATUS=0
  node "$ANALYZER" "$fixture" "$LOG" || ANALYSIS_STATUS=$?
  COVERAGE_STATUS=0
  if [[ "$READER_ACCEPTANCE" = "1" ]]; then
    node "$COVERAGE_GATE" --streams "$STREAM_SCOPE" "$LOG" || COVERAGE_STATUS=$?
  fi
  OBSERVED_READER_STATUS=0
  node "$READER_GATE" "$LOG" || OBSERVED_READER_STATUS=$?
  if [[ "$RUNTIME_STATUS" -ne 0 || "$ANALYSIS_STATUS" -ne 0 || "$COVERAGE_STATUS" -ne 0 || "$OBSERVED_READER_STATUS" -ne 0 ]]; then
    SOFT_FAILURES=$((SOFT_FAILURES+1))
  fi
  if [[ "$OBSERVED_READER_STATUS" -ne 0 ]]; then READER_FAILURES=$((READER_FAILURES+1)); fi
  echo "FIELD_NATIVE_CORPUS_MOBILE_STATUS fixture=$fixture runtime=$RUNTIME_STATUS collection=$ANALYSIS_STATUS coverage=$COVERAGE_STATUS reader_observed=$OBSERVED_READER_STATUS blocking=false stream_scope=$STREAM_SCOPE frontend_dir=$FRONT_DIR"
done

# One-at-a-time adaptive fallback. Reuse the same emulator/app/Gradle task;
# only providers with a clean zero-stream result are restaged for the next title.
export NIAKVIO_TARGET_MANIFEST="$TARGET_MANIFEST"
export NIAKVIO_RESOLVED_MANIFEST_URL="$MANIFEST_URL"
export NIAKVIO_RESOLVED_ALLOW_LOCAL="$ALLOW_LOCAL_MANIFEST"
export NIAKVIO_MOBILE_TASK="$MOBILE_TASK"
bash "${NIAKVIO}/scripts/run_native_adaptive_catalog_fallbacks.sh" mobile "${FIXTURES[@]}" || SOFT_FAILURES=$((SOFT_FAILURES+1))

for fixture in "${FIXTURES[@]}"; do
  LOG="${WORKSPACE}/mobile-native-corpus-${fixture}.log"
  if [[ ! -s "$LOG" ]]; then
    printf 'FIELD_NATIVE_SMOKE_DIAGNOSTIC_PLACEHOLDER client=mobile fixture=%s reason=no_route_log\n' "$fixture" > "$LOG"
  fi
done

LOGS=("${WORKSPACE}"/mobile-native-corpus-*.log)
MATRIX_STATUS=0
MATRIX_FIXTURE_ARGS=()
# A focused request executes only its explicit fixture(s), mirroring TV.
# Ordinary and rotating corpus runs retain the full declared-lane gate.
if [[ ( -n "$TARGET_FIXTURE" && "$TARGET_FIXTURE" != "all" ) || -n "$TARGET_FIXTURES" ]]; then
  for fixture in "${FIXTURES[@]}"; do
    MATRIX_FIXTURE_ARGS+=(--target-fixture "$fixture")
  done
fi
python3 "$NIAKVIO/scripts/gate_native_declared_provider_matrix.py" \
  --client mobile \
  --manifest "$NIAKVIO/$TARGET_MANIFEST" \
  --corpus "$NIAKVIO/.github/triggers/nuvio-client-lab.json" \
  "${MATRIX_FIXTURE_ARGS[@]}" \
  "${LOGS[@]}" || MATRIX_STATUS=$?
APP_SELECTION_STATUS=0
python3 "$APP_SELECTION_GATE" --client mobile "${LOGS[@]}" || APP_SELECTION_STATUS=$?
SMOKE_STATUS=0
node "$SMOKE_GATE" "${LOGS[@]}" || SMOKE_STATUS=$?
FINAL_STATUS=$SMOKE_STATUS
if [[ "$MATRIX_STATUS" -ne 0 || "$APP_SELECTION_STATUS" -ne 0 ]]; then FINAL_STATUS=2; fi
READER_STATE=healthy
if [[ "$READER_FAILURES" -gt 0 ]]; then READER_STATE=degraded; fi
echo "FIELD_NATIVE_CORPUS_MOBILE_SUITE_STATUS status=$FINAL_STATUS soft_failures=$SOFT_FAILURES reader_state=$READER_STATE reader_failures=$READER_FAILURES matrix_status=$MATRIX_STATUS app_selection_status=$APP_SELECTION_STATUS fixtures=${#FIXTURES[@]} clients=1 provider=${TARGET_PROVIDER:-all} configured_acceptance_provider_scope=$CONFIGURED_ACCEPTANCE_PROVIDER_SCOPE manifest=$TARGET_MANIFEST gate=production_player_reached evidence_root=$EVIDENCE_ROOT"
exit "$FINAL_STATUS"