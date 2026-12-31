#!/usr/bin/env bash
# PR reader trigger: route-list execution stays inside this shell so one emulator boot is reused.
set -u

if [[ "${GITHUB_EVENT_NAME:-}" = "pull_request" ]]; then
  export NIAKVIO_PR_PROVIDER_LIMIT="${NIAKVIO_PR_PROVIDER_LIMIT:-8}"
fi

WORKSPACE="${GITHUB_WORKSPACE}"
NIAKVIO="${WORKSPACE}/niakvio"
TV_ROOT="${WORKSPACE}/nuvio-tv"
ANALYZER="${NIAKVIO}/scripts/analyze_native_corpus_collection.cjs"
READER_GATE="${NIAKVIO}/scripts/gate_native_reader_result.cjs"
COVERAGE_GATE="${NIAKVIO}/scripts/gate_native_reader_coverage.cjs"
SMOKE_GATE="${NIAKVIO}/scripts/gate_native_player_reached.cjs"
IDENTITY_SIDECAR="${NIAKVIO}/scripts/native_provider_identity_sidecar.cjs"
IDENTITY_PLAYBACK_GATE="${NIAKVIO}/scripts/gate_native_identity_playback_join.cjs"
RESTAGE="${NIAKVIO}/scripts/restage_native_corpus_client.py"
ACCEPTANCE_PREPARE="${NIAKVIO}/scripts/prepare_native_reader_acceptance.py"
INSTRUMENTER="${NIAKVIO}/scripts/instrument_native_client_evidence.py"
REPOSITORY_HTTP_INSTRUMENTER="${NIAKVIO}/scripts/instrument_native_repository_http_evidence.py"
REQUEST_CONTRACT="${NIAKVIO}/scripts/augment_native_corpus_request_contract.py"
PROVIDER_LOADING="${NIAKVIO}/scripts/augment_native_provider_loading_compat.py"
TV_HILT_FINALIZER="${NIAKVIO}/scripts/finalize_native_tv_test_entrypoint.py"
REPOSITORY_RESOLVER="${NIAKVIO}/scripts/resolve_native_repository.sh"
LAB_TRANSPORT="${NIAKVIO}/scripts/configure_native_android_lab_transport.py"
FRONTEND_CAPTURE="${NIAKVIO}/scripts/capture_native_device_frontend.sh"
FRONTEND_WATCHER="${NIAKVIO}/scripts/watch_native_device_frontend.sh"
CHECKPOINT_TOOL="${NIAKVIO}/scripts/native_tv_route_checkpoint.py"
EVIDENCE_ROOT="${WORKSPACE}/native-evidence/tv"
TEST_SOURCE="${TV_ROOT}/app/src/androidTest/java/com/nuvio/tv/core/plugin/NiakvioNativeCorpusTvTest.kt"
# Diagnostic-only targeted native runs need more than one canonical fixture.
# The shared full-catalogue smoke lane retains its cheap 1-per-lane baseline.
NATIVE_ROTATING_PER_LANE=1
case "${NIAKVIO_TARGET_PROVIDER:-declared-type}" in
  ""|all|fixture|declared-type) ;;
  *)
    if [[ -z "${NIAKVIO_TARGET_FIXTURES:-}" && ( -z "${NIAKVIO_TARGET_FIXTURE:-}" || "${NIAKVIO_TARGET_FIXTURE:-}" = "all" ) ]]; then
      NATIVE_ROTATING_PER_LANE=2
    fi
    ;;
esac
DEFAULT_FIXTURES=()
while IFS= read -r fixture; do
  [[ -n "$fixture" ]] && DEFAULT_FIXTURES+=("$fixture")
done < <(python3 "${NIAKVIO}/scripts/rotating_corpus.py" select --lane all --count-per-lane "$NATIVE_ROTATING_PER_LANE")
[[ ${#DEFAULT_FIXTURES[@]} -eq $((3 * NATIVE_ROTATING_PER_LANE)) ]] || {
  echo "rotating corpus must select movie/tv/anime with $NATIVE_ROTATING_PER_LANE fixtures per lane" >&2
  exit 2
}
TARGET_FIXTURE="${NIAKVIO_TARGET_FIXTURE:-}"
TARGET_FIXTURES="${NIAKVIO_TARGET_FIXTURES:-}"
TARGET_PROVIDER="${NIAKVIO_TARGET_PROVIDER:-declared-type}"
TARGET_MANIFEST="${NIAKVIO_TARGET_MANIFEST:-manifest.json}"
PLAYER_PROBES="${NIAKVIO_PLAYER_PROBES:-1}"
READER_ACCEPTANCE="${NIAKVIO_READER_ACCEPTANCE:-0}"
PRIMARY_FIXTURE="${NIAKVIO_PRIMARY_FIXTURE:-interstellar}"
PRIMARY_STREAM_SCOPE="${NIAKVIO_PRIMARY_STREAM_SCOPE:-all}"
REGRESSION_STREAM_SCOPE="${NIAKVIO_REGRESSION_STREAM_SCOPE:-all}"
TV_PRIORITY_APPEND="${NIAKVIO_TV_PRIORITY_APPEND:-0}"
ROUTE_TIMEOUT_MINUTES="${NIAKVIO_TV_ROUTE_TIMEOUT_MINUTES:-45}"
CHECKPOINT_ROOT="${NIAKVIO_TV_CHECKPOINT_DIR:-${EVIDENCE_ROOT}/checkpoints}"
RESUME_CHECKPOINT_ROOT="${NIAKVIO_TV_RESUME_CHECKPOINT_DIR:-${CHECKPOINT_ROOT}}"
SOURCE_SHA="${NIAKVIO_SOURCE_SHA:-$(git -C "$NIAKVIO" rev-parse HEAD)}"
SOURCE_REPOSITORY="${GITHUB_REPOSITORY:-niakw/NiakVIO}"
source "$REPOSITORY_RESOLVER"
resolve_native_repository tv 10.0.2.2 18765 || exit $?
trap cleanup_native_repository EXIT
MANIFEST_URL="$NIAKVIO_RESOLVED_MANIFEST_URL"
ALLOW_LOCAL_MANIFEST="$NIAKVIO_RESOLVED_ALLOW_LOCAL"
PROVIDER_LOADING_URL_ARGS=()
if [[ "$ALLOW_LOCAL_MANIFEST" = "1" ]]; then PROVIDER_LOADING_URL_ARGS+=(--allow-local-lab-url); fi
# A candidate must execute its SHA-attested staged asset in the *real*
# PluginRuntime, not just copy it next to an official manager execution of
# published bytes. Normal TV tests still use PluginManager exclusively.
if [[ -n "${NIAKVIO_NATIVE_CANDIDATE_SHA256:-}" ]]; then
  if [[ ! "$NIAKVIO_NATIVE_CANDIDATE_SHA256" =~ ^[0-9a-f]{64}$ || "$TARGET_PROVIDER" = "declared-type" ]]; then
    echo "FIELD_NATIVE_CANDIDATE_ORACLE_ERROR reason=invalid_or_unscoped_candidate" >&2
    exit 2
  fi
  PROVIDER_LOADING_URL_ARGS+=(--candidate-execution-sha256 "$NIAKVIO_NATIVE_CANDIDATE_SHA256")
  echo "FIELD_NATIVE_CANDIDATE_ORACLE_ENABLED sha256=$NIAKVIO_NATIVE_CANDIDATE_SHA256 official_plugin_manager=true production_playback_authority=false"
fi
CONFIGURED_ACCEPTANCE_PROVIDER_SCOPE="$(python3 - <<'PY' 2>/dev/null || true
import json
import os
from pathlib import Path
path = Path(os.environ['GITHUB_WORKSPACE']) / 'niakvio/.github/triggers/nuvio-client-lab.json'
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

# Mandatory regressions are additive to rotating discovery and must not be
# skipped after a positive result in the same lane.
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

# TV is the primary user-impact signal. On the production manifest baseline, always
# append the small collision/remake regression set even when the caller requests only
# the generic representative movie/series/anime trio. Candidate Brain retests use a
# different manifest path and intentionally keep their bounded original fixture set.
TV_PRIORITY_FIXTURES=()
if [[ "$TARGET_MANIFEST" = "manifest.json" && "$TV_PRIORITY_APPEND" = "1" ]]; then
  while IFS= read -r fixture; do
    [[ -n "$fixture" ]] && TV_PRIORITY_FIXTURES+=("$fixture")
  done < <(python3 - <<'PY' 2>/dev/null || true
import json
import os
from pathlib import Path
path = Path(os.environ['GITHUB_WORKSPACE']) / 'niakvio/.github/triggers/nuvio-client-lab.json'
try:
    data = json.loads(path.read_text(encoding='utf-8'))
    for fixture in (data.get('native_reader_acceptance') or {}).get('tv_priority_regressions') or []:
        print(str(fixture))
except Exception:
    pass
PY
)
  for priority_fixture in "${TV_PRIORITY_FIXTURES[@]}"; do
    already=false
    for existing_fixture in "${FIXTURES[@]}"; do
      if [[ "$existing_fixture" = "$priority_fixture" ]]; then already=true; break; fi
    done
    if [[ "$already" != "true" ]]; then FIXTURES+=("$priority_fixture"); fi
  done
fi

SOFT_FAILURES=0
READER_FAILURES=0
IDENTITY_JOIN_FAILURES=0
PROVIDER_ARGS=()
if [[ -n "$TARGET_PROVIDER" && "$TARGET_PROVIDER" != "all" && "$TARGET_PROVIDER" != "fixture" ]]; then PROVIDER_ARGS=(--provider "$TARGET_PROVIDER"); fi

mkdir -p "$EVIDENCE_ROOT" "$CHECKPOINT_ROOT"
if ! [[ "$ROUTE_TIMEOUT_MINUTES" =~ ^[0-9]+$ ]] || (( ROUTE_TIMEOUT_MINUTES < 10 || ROUTE_TIMEOUT_MINUTES > 90 )); then
  echo "invalid NIAKVIO_TV_ROUTE_TIMEOUT_MINUTES=$ROUTE_TIMEOUT_MINUTES" >&2
  exit 2
fi
MANIFEST_PATH="${NIAKVIO}/${TARGET_MANIFEST}"
TARGETED_CANONICAL_FILTER=0
# Targeted native experiments with no explicit fixture must sample the
# provider's CANONICAL semantic lanes. A TV transport alias for anime never
# forces an unrelated live-action series into the native proof denominator.
if [[ -n "$TARGET_PROVIDER" && "$TARGET_PROVIDER" != "all" && "$TARGET_PROVIDER" != "fixture" && "$TARGET_PROVIDER" != "declared-type" && -z "$TARGET_FIXTURES" && ( -z "$TARGET_FIXTURE" || "$TARGET_FIXTURE" = "all" ) ]]; then
  SELECTED_CANONICAL_FIXTURES=()
  args=(--manifest "$MANIFEST_PATH" --provider "$TARGET_PROVIDER"
    --retest-results "${NIAKVIO}/automation/provider-retest-latest.json"
    --retest-evidence "${NIAKVIO}/automation/provider-retest-brain-evidence-latest.json"
    --retest-history "${NIAKVIO}/automation/provider-retest-brain-evidence-history.json")
  for fixture in "${FIXTURES[@]}"; do args+=(--fixture "$fixture"); done
  canonical_output="$(python3 "${NIAKVIO}/scripts/select_native_target_fixtures.py" "${args[@]}")" || {
    echo "FIELD_NATIVE_TARGET_CORPUS_ERROR provider=$TARGET_PROVIDER reason=no_canonical_fixtures" >&2
    exit 2
  }
  while IFS= read -r fixture; do
    [[ -n "$fixture" ]] && SELECTED_CANONICAL_FIXTURES+=("$fixture")
  done <<< "$canonical_output"
  [[ ${#SELECTED_CANONICAL_FIXTURES[@]} -gt 0 ]] || exit 2
  # Exact current-provider Node positives only prioritize same-work diagnosis.
  NODE_LEDGER="${NIAKVIO}/automation/native-node-source-witnesses.json"
  if [[ -f "$NODE_LEDGER" ]]; then
    witness_args=(--manifest "$MANIFEST_PATH" --provider "$TARGET_PROVIDER" --ledger "$NODE_LEDGER")
    for fixture in "${SELECTED_CANONICAL_FIXTURES[@]}"; do witness_args+=(--selected "$fixture"); done
    for fixture in "${FIXTURES[@]}"; do witness_args+=(--rotating "$fixture"); done
    adjusted="$(python3 "${NIAKVIO}/scripts/native_node_witness_schedule.py" "${witness_args[@]}")" || exit 2
    SELECTED_CANONICAL_FIXTURES=()
    while IFS= read -r fixture; do [[ -n "$fixture" ]] && SELECTED_CANONICAL_FIXTURES+=("$fixture"); done <<< "$adjusted"
  fi
  FIXTURES=("${SELECTED_CANONICAL_FIXTURES[@]}")
  TARGETED_CANONICAL_FILTER=1
  echo "FIELD_NATIVE_TARGET_CORPUS provider=$TARGET_PROVIDER canonical_only=true fixtures=${#FIXTURES[@]} names=${FIXTURES[*]} publication_authority=false"
fi
python3 "$LAB_TRANSPORT" "$TV_ROOT/app/src/androidTest/AndroidManifest.xml" || exit $?
python3 "$INSTRUMENTER" tv "$TV_ROOT" || exit $?
python3 "$REPOSITORY_HTTP_INSTRUMENTER" tv "$TV_ROOT" || exit $?
python3 "$NIAKVIO/scripts/instrument_native_tv_phase_timing.py" "$TV_ROOT" || {
  echo "FIELD_NATIVE_TV_PHASE_TIMING_INSTRUMENTATION status=failed proof_authority=false" >&2
  exit 2
}
python3 "$NIAKVIO/scripts/apply_native_tv_tls_session_reuse.py" "$TV_ROOT" || {
  echo "FIELD_NATIVE_TV_TLS_REUSE status=failed proof_authority=false" >&2
  exit 2
}
if [[ -n "${GITHUB_ENV:-}" ]]; then echo "NIAKVIO_BRAIN_NONBLOCKING=1" >> "$GITHUB_ENV"; fi

echo "FIELD_NATIVE_CORPUS_TV_PROFILE fixtures=${#FIXTURES[@]} tv_priority_fixtures=${#TV_PRIORITY_FIXTURES[@]} provider=${TARGET_PROVIDER:-all} configured_acceptance_provider_scope=$CONFIGURED_ACCEPTANCE_PROVIDER_SCOPE manifest=$TARGET_MANIFEST player_probes=$PLAYER_PROBES reader_outcome=observational reader_acceptance=$READER_ACCEPTANCE primary_stream_scope=$PRIMARY_STREAM_SCOPE regression_stream_scope=$REGRESSION_STREAM_SCOPE reuse_avd=true reuse_gradle_daemon=true live_logcat=true full_backend_evidence=true repository_http_evidence=true frontend_timeline=true official_repository_loading=true local_manifest=$ALLOW_LOCAL_MANIFEST smoke_gate=player_reached pr_provider_limit=${NIAKVIO_PR_PROVIDER_LIMIT:-default}"
for fixture in "${FIXTURES[@]}"; do
  echo "===== TV CORPUS FIXTURE: $fixture ====="
  STREAM_SCOPE="$REGRESSION_STREAM_SCOPE"
  if [[ "$fixture" = "$PRIMARY_FIXTURE" ]]; then STREAM_SCOPE="$PRIMARY_STREAM_SCOPE"; fi
  PROVIDER_SCOPE="${TARGET_PROVIDER:-all}"
  if [[ "$READER_ACCEPTANCE" = "1" ]]; then
    if [[ -z "$PROVIDER_SCOPE" || "$PROVIDER_SCOPE" = "fixture" ]]; then PROVIDER_SCOPE="$CONFIGURED_ACCEPTANCE_PROVIDER_SCOPE"; fi
    if [[ -z "$PROVIDER_SCOPE" ]]; then PROVIDER_SCOPE="fixture"; fi
  fi
  LOG="${WORKSPACE}/tv-native-corpus-${fixture}.log"
  CHECKPOINT="${CHECKPOINT_ROOT}/${fixture}.json"
  RESUME_CHECKPOINT="${RESUME_CHECKPOINT_ROOT}/${fixture}.json"
  if python3 "$CHECKPOINT_TOOL" verify \
      --checkpoint "$RESUME_CHECKPOINT" --log "$LOG" --fixture "$fixture" \
      --manifest "$MANIFEST_PATH" --client-root "$TV_ROOT" \
      --provider-scope "$PROVIDER_SCOPE" --stream-scope "$STREAM_SCOPE"; then
    echo "FIELD_NATIVE_CORPUS_TV_RESUME fixture=$fixture checkpoint=$RESUME_CHECKPOINT reused=true"
    continue
  fi
  if [[ "$READER_ACCEPTANCE" = "1" ]]; then
    python3 "$ACCEPTANCE_PREPARE" tv --fixture "$fixture" --workspace "$WORKSPACE" --provider "$PROVIDER_SCOPE" --streams "$STREAM_SCOPE" --manifest "$TARGET_MANIFEST" || { SOFT_FAILURES=$((SOFT_FAILURES+1)); continue; }
  else
    python3 "$RESTAGE" tv --fixture "$fixture" --workspace "$WORKSPACE" "${PROVIDER_ARGS[@]}" --player-probes "$PLAYER_PROBES" --manifest "$TARGET_MANIFEST" || { SOFT_FAILURES=$((SOFT_FAILURES+1)); continue; }
  fi

  python3 "$REQUEST_CONTRACT" tv --fixture "$fixture" --manifest "$TARGET_MANIFEST" --source "$TEST_SOURCE" || { SOFT_FAILURES=$((SOFT_FAILURES+1)); continue; }
  python3 "$PROVIDER_LOADING" tv --manifest "$TARGET_MANIFEST" --manifest-url "$MANIFEST_URL" --source "$TEST_SOURCE" "${PROVIDER_LOADING_URL_ARGS[@]}" || { SOFT_FAILURES=$((SOFT_FAILURES+1)); continue; }
  python3 "$TV_HILT_FINALIZER" "$TEST_SOURCE" || { SOFT_FAILURES=$((SOFT_FAILURES+1)); continue; }

  FRONT_DIR="${EVIDENCE_ROOT}/${fixture}"
  FRONT_LOG="${WORKSPACE}/tv-native-frontend-${fixture}.log"
  GRADLE_LOG="${FRONT_DIR}/gradle.log"
  mkdir -p "$FRONT_DIR"
  rm -f "$FRONT_LOG" "$GRADLE_LOG" "$LOG"
  IDENTITY_SIDECAR_FILE="$FRONT_DIR/provider-identity.json"
  IDENTITY_SIDECAR_STATUS=0
  # Compile the exact fixture-instrumented test APK before the Node provider
  # probe. Cold Gradle packaging must not sit between the sidecar observation
  # and the native playback attempt it is compared against.
  if [[ -n "$TARGET_PROVIDER" && "$TARGET_PROVIDER" != "declared-type" && "$TARGET_PROVIDER" != "all" && "$TARGET_PROVIDER" != "fixture" ]]; then
    GRADLE_PREBUILD_LOG="$FRONT_DIR/gradle-prebuild.log"
    rm -f "$GRADLE_PREBUILD_LOG"
    PREBUILD_STATUS=0
    timeout --signal=TERM --kill-after=2m "${ROUTE_TIMEOUT_MINUTES}m" "$TV_ROOT/gradlew" -p "$TV_ROOT" :app:assembleFullDebug :app:assembleFullDebugAndroidTest --console=plain --max-workers=1 2>&1 | tee "$GRADLE_PREBUILD_LOG"
    PREBUILD_STATUS=${PIPESTATUS[0]}
    echo "FIELD_NATIVE_ANDROID_PREBUILD client=tv fixture=$fixture provider=$TARGET_PROVIDER status=$([[ "$PREBUILD_STATUS" -eq 0 ]] && echo ready || echo failed) exit_code=$PREBUILD_STATUS proof_authority=false"
  else
    rm -f "$IDENTITY_SIDECAR_FILE"
  fi
  adb logcat -c || true
  # Save only structured official test events. Raw runtime/provider logcat
  # can contain API credentials and signed media URLs; transient console
  # diagnostics have a separate, enum-only sanitizer.
   # Direct O_APPEND sinks preserve exact sanitized log evidence while ensuring
   # child loggers cannot inherit emulator-runner stdout through an orphan tee.
   # Watchers read the same live log; stop/wait their owned PIDs before analysis.
  adb logcat -v brief NiakvioCorpus:V NiakvioEvidence:V '*:S' >> "$LOG" 2>&1 &
  LOGCAT_PID=$!
  bash "$FRONTEND_WATCHER" tv "$FRONT_DIR" "$FRONTEND_CAPTURE" "$LOG" > "$FRONT_LOG" 2>&1 &
  WATCH_PID=$!

  # A separate exact-fixture watcher only captures the genuine CORPUS_END.
  # Earlier ADB screenshots cannot backlog this terminal evidence; no image
  # receipt is invented if the emulator or the official test never reaches it.
  TERMINAL_WATCH_PID=""
  TERMINAL_WATCH_LOG="$FRONT_DIR/corpus-end-watcher.log"
  if [[ -n "$TARGET_PROVIDER" && "$TARGET_PROVIDER" != "all" && "$TARGET_PROVIDER" != "fixture" && "$TARGET_PROVIDER" != "declared-type" ]]; then
    bash "$NIAKVIO/scripts/watch_native_corpus_end.sh" tv "$LOG" "$fixture" "$FRONT_DIR/corpus-end" "$FRONTEND_CAPTURE" > "$TERMINAL_WATCH_LOG" 2>&1 &
    TERMINAL_WATCH_PID=$!
  fi

  # Copy UIAutomator frames while the test APK and app cache still exist.
  # The previous after-Gradle-only export could lose them at teardown.
  LIVE_EXPORT_PID=""
  if [[ -n "${TARGET_PROVIDER:-}" && "$TARGET_PROVIDER" != "all" && "$TARGET_PROVIDER" != "declared-type" && "$TARGET_PROVIDER" != "fixture" ]]; then
    export_wait=$((ROUTE_TIMEOUT_MINUTES * 60 + 120))
    (( export_wait > 3600 )) && export_wait=3600
    bash "$NIAKVIO/scripts/export_native_player_live_frames.sh" "$LOG" "$fixture" "$FRONT_DIR" "$export_wait" > "$FRONT_DIR/player-live-export.log" 2>&1 &
    LIVE_EXPORT_PID=$!
  fi

  # Run the bounded same-provider Node identity probe immediately before the
  # native instrumentation task, with the test APK already packaged.
  if [[ -n "$TARGET_PROVIDER" && "$TARGET_PROVIDER" != "declared-type" && "$TARGET_PROVIDER" != "all" && "$TARGET_PROVIDER" != "fixture" ]]; then
    node "$IDENTITY_SIDECAR" \
      --root "$NIAKVIO" --manifest "$TARGET_MANIFEST" \
      --provider "$TARGET_PROVIDER" --fixture "$fixture" \
      --source-sha "$SOURCE_SHA" --output "$IDENTITY_SIDECAR_FILE" \
      || IDENTITY_SIDECAR_STATUS=$?
    if [[ "$IDENTITY_SIDECAR_STATUS" -ne 0 ]]; then
      echo "FIELD_NATIVE_PROVIDER_IDENTITY_SIDECAR provider=$TARGET_PROVIDER fixture=$fixture status=unavailable playback_authority=false"
    fi
  fi

  RUNTIME_STATUS=0
  RUNTIME_GUARD_ACTIVE=false
  if grep -Fq "NIAKVIO_TV_POST_FETCH_TIMEOUT_GUARD_V1" "${TV_ROOT:-}/app/src/full/java/com/nuvio/tv/core/plugin/PluginRuntime.kt" 2>/dev/null; then
    RUNTIME_GUARD_ACTIVE=true
  fi
  # NiakVIO targeted corpus runs must execute ONLY the generated instrumentation
  # class. The official upstream APK also ships unrelated stress/network tests;
  # running all tests can consume the whole route budget before our evidence.
  # Keep the broad baseline unchanged. Do NOT exclude any NiakVIO test method.
  GRADLE_TEST_CLASS_ARGS=()
  if [[ -n "$TARGET_PROVIDER" && "$TARGET_PROVIDER" != "all" && "$TARGET_PROVIDER" != "fixture" && "$TARGET_PROVIDER" != "declared-type" ]]; then
    GRADLE_TEST_CLASS_ARGS=("-Pandroid.testInstrumentationRunnerArguments.class=com.nuvio.tv.core.plugin.NiakvioNativeCorpusTvTest")
  fi
  echo "FIELD_NATIVE_TV_INSTRUMENTATION_SCOPE class_only=$([[ ${#GRADLE_TEST_CLASS_ARGS[@]} -gt 0 ]] && echo true || echo false) official_client_unmodified=$([[ "${RUNTIME_GUARD_ACTIVE:-false}" = true ]] && echo false || echo true) diagnostic_post_fetch_timeout_guard=${RUNTIME_GUARD_ACTIVE:-false} full_niakvio_test_class=true"
  timeout --signal=TERM --kill-after=2m "${ROUTE_TIMEOUT_MINUTES}m" "$TV_ROOT/gradlew" -p "$TV_ROOT" :app:connectedFullDebugAndroidTest "${GRADLE_TEST_CLASS_ARGS[@]}" --console=plain --max-workers=1 2>&1 | tee "$GRADLE_LOG"
  RUNTIME_STATUS=${PIPESTATUS[0]}
  if [[ "$RUNTIME_STATUS" -eq 124 || "$RUNTIME_STATUS" -eq 137 ]]; then
    echo "FIELD_NATIVE_CORPUS_TV_ROUTE_TIMEOUT fixture=$fixture minutes=$ROUTE_TIMEOUT_MINUTES status=$RUNTIME_STATUS" | tee -a "$GRADLE_LOG"
  fi
  sleep 1
  if [[ -n "$LIVE_EXPORT_PID" ]]; then
    # Short grace for final logcat flush; never leave an ADB poller running.
    sleep 1
    kill "$LIVE_EXPORT_PID" 2>/dev/null || true
    wait "$LIVE_EXPORT_PID" 2>/dev/null || true
  fi
  # Wait only for a real matching terminal snapshot. The dedicated watcher
  # cannot turn a missing backend terminal into a fabricated screenshot.
  if [[ -n "$TERMINAL_WATCH_PID" ]]; then
    if grep -Fq "FIELD_NATIVE_CORPUS_END client=tv fixture=$fixture " "$LOG"; then
      for ((receipt_poll=0;receipt_poll<80;receipt_poll++)); do
        if grep -Fq "FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=corpus-end " "$TERMINAL_WATCH_LOG"; then break; fi
        if ! kill -0 "$TERMINAL_WATCH_PID" 2>/dev/null; then break; fi
        sleep 0.1
      done
    fi
    kill "$TERMINAL_WATCH_PID" 2>/dev/null || true
    wait "$TERMINAL_WATCH_PID" 2>/dev/null || true
  fi
  # Either watcher can supply the actual CORPUS_END image receipt. The
  # completeness gate remains unchanged and still rejects all missing phases.
  bash "$NIAKVIO/scripts/drain_native_frontend_phase.sh" tv "$LOG" "$FRONT_LOG" "$WATCH_PID" 12 "$TERMINAL_WATCH_LOG"
  kill "$WATCH_PID" 2>/dev/null || true
  wait "$WATCH_PID" 2>/dev/null || true
  kill "$LOGCAT_PID" 2>/dev/null || true
  wait "$LOGCAT_PID" 2>/dev/null || true
  # Wait for the direct O_APPEND logcat writer to exit before adding
  # the real terminal screenshot receipt; never infer or synthesize one.
  # No untracked tee inherits stdout after the native suite terminates.
  [[ ! -s "$TERMINAL_WATCH_LOG" ]] || cat "$TERMINAL_WATCH_LOG" >> "$LOG"

  # Live exporter executes before Gradle teardown. Retry once after the
  # test only for frames not already exported and preserve any valid PNG.
  # Both diagnostic markers remain non-authoritative for content identity.
  if [[ -n "${TARGET_PROVIDER:-}" && "$TARGET_PROVIDER" != "all" && "$TARGET_PROVIDER" != "declared-type" && "$TARGET_PROVIDER" != "fixture" ]]; then
    [[ ! -s "$FRONT_DIR/player-live-export.log" ]] || cat "$FRONT_DIR/player-live-export.log" >> "$LOG"
    bash "$NIAKVIO/scripts/export_native_player_live_frames.sh" "$LOG" "$fixture" "$FRONT_DIR" 0 | tee -a "$LOG"
    capture_frames=0
    for frame in 0 1; do
      if python3 - "$FRONT_DIR/official-player-live-${frame}.png" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1])
try:
    with p.open('rb') as stream:
        signature=stream.read(8)
    valid=signature==b"\x89PNG\r\n\x1a\n" and p.stat().st_size>=4096
except OSError:
    valid=False
raise SystemExit(0 if valid else 1)
PY
      then
        capture_frames=$((capture_frames+1))
      fi
    done
    echo "FIELD_NATIVE_PLAYER_VISIBLE_ARTIFACT client=tv fixture=$fixture frames=$capture_frames source=inside_production_player proof_authority=false" | tee -a "$LOG"
  # SurfaceView buffer provenance requires an exact official in-activity
  # PixelCopy receipt AND CRC-validated private PNG export. A black window
  # screenshot alone is not a verdict on a hardware video surface.
  python3 "$NIAKVIO/scripts/native_tv_surface_ownership.py" \
    --log "$LOG" --folder "$FRONT_DIR" --fixture "$fixture" | tee -a "$LOG"
  fi

  # The normal logcat filter records only explicit structured native markers.
  # Official PluginRuntime instead prints JavaScript console to dynamic tags
  # "Plugin:<repo-id>:<provider>". A bounded end-of-fixture dump is read
  # transiently and immediately reduced to enum-only evidence: never store
  # or echo the raw Android log, signed URLs, headers, or stack traces.
  if [[ -n "${TARGET_PROVIDER:-}" ]]; then
    timeout --signal=TERM --kill-after=3s 15s adb logcat -d -v brief 2>/dev/null \
      | python3 -u "${NIAKVIO}/scripts/sanitize_native_plugin_console.py" \
          --client tv --provider "$TARGET_PROVIDER" --fixture "$fixture" >> "$LOG" \
      || echo "FIELD_NATIVE_QUICKJS_DIAGNOSTIC_SUMMARY client=tv fixture=$fixture events=0 status=collector_failed raw_content_logged=false phases=call:0,result:0,error:0,missing_export:0 blocking_stage=collector_failed timeout_origin=none" >> "$LOG"
  fi

  echo "FIELD_NATIVE_EVIDENCE_INSTRUMENTED client=tv" | tee -a "$LOG"
  cat "$FRONT_LOG" >> "$LOG" 2>/dev/null || true

  # Emit only privacy-reviewed context-overlap metrics into the exact
  # fixture log consumed by Brain. The helper is independent and testable;
  # URLs and URL digests never leave the sidecar process.
  if [[ -s "$IDENTITY_SIDECAR_FILE" ]]; then
    python3 "$NIAKVIO/scripts/emit_native_node_context_marker.py" \
      --sidecar "$IDENTITY_SIDECAR_FILE" --provider "${TARGET_PROVIDER,,}" \
      --fixture "$fixture" --source-sha "$SOURCE_SHA" | tee -a "$LOG"
  fi

  # The generated test must prove that the candidate bytes were actually
  # executed, and that its result was observed, before any diagnostic verdict.
  # This is a separate oracle from production playback verification.
  if [[ -n "${NIAKVIO_NATIVE_CANDIDATE_SHA256:-}" ]]; then
    if ! grep -Fq "FIELD_NATIVE_CANDIDATE_RUNTIME_BYTE_CHECK client=tv" "$LOG" \
      || ! grep -Fq "sha256=$NIAKVIO_NATIVE_CANDIDATE_SHA256 matched=true runtime=official_plugin_manager" "$LOG" \
      || ! grep -Fq "FIELD_NATIVE_CANDIDATE_RUNTIME_RESULT client=tv" "$LOG" \
      || ! grep -Fq "FIELD_NATIVE_CANDIDATE_RESTORED client=tv" "$LOG"; then
      echo "FIELD_NATIVE_CANDIDATE_ORACLE_FAILED fixture=$fixture reason=exact_candidate_execution_or_terminal_missing authority=none" | tee -a "$LOG"
      SOFT_FAILURES=$((SOFT_FAILURES+1))
    else
      echo "FIELD_NATIVE_CANDIDATE_ORACLE_OBSERVED fixture=$fixture sha256=$NIAKVIO_NATIVE_CANDIDATE_SHA256 byte_matched=true runtime_result_observed=true production_playback_authority=false" | tee -a "$LOG"
    fi
  fi

  ANALYSIS_STATUS=0
  node "$ANALYZER" "$fixture" "$LOG" || ANALYSIS_STATUS=$?
  COVERAGE_STATUS=0
  if [[ "$READER_ACCEPTANCE" = "1" ]]; then
    node "$COVERAGE_GATE" --streams "$STREAM_SCOPE" "$LOG" || COVERAGE_STATUS=$?
  fi
  OBSERVED_READER_STATUS=0
  node "$READER_GATE" "$LOG" || OBSERVED_READER_STATUS=$?
  # A compiler dependency HTTP 429 means no official provider executed. Emit
  # only a fixture-scoped sanitized infra marker, not a fake digest failure.
  if [[ -n "$TARGET_PROVIDER" && "$TARGET_PROVIDER" != "all" &&
        "$TARGET_PROVIDER" != "declared-type" && "$TARGET_PROVIDER" != "fixture" ]]; then
    python3 "$NIAKVIO/scripts/native_gradle_environment_probe.py" \
      --gradle-log "$GRADLE_LOG" --fixture-log "$LOG" \
      --fixture "$fixture" --provider "${TARGET_PROVIDER,,}" \
      --runtime-status "$RUNTIME_STATUS" | tee -a "$LOG"
  fi
  IDENTITY_JOIN_STATUS=0
  IDENTITY_CANDIDATE_ARGS=()
  if [[ -n "${NIAKVIO_NATIVE_CANDIDATE_SHA256:-}" ]]; then
    IDENTITY_CANDIDATE_ARGS+=(--candidate-sha256 "$NIAKVIO_NATIVE_CANDIDATE_SHA256")
  fi
  if [[ -s "$IDENTITY_SIDECAR_FILE" ]]; then
    # The Brain reads fixture LOGS, not job-console stdout. Keep the emitted
    # allowlisted causal verdict and preserve BOTH process exit codes.
    node "$IDENTITY_PLAYBACK_GATE" \
      --sidecar "$IDENTITY_SIDECAR_FILE" --log "$LOG" --client tv \
      --provider "$TARGET_PROVIDER" --fixture "$fixture" --source-sha "$SOURCE_SHA" \
      "${IDENTITY_CANDIDATE_ARGS[@]}" \
      2>&1 | tee -a "$LOG"
    identity_join_pipe=("${PIPESTATUS[@]}")
    IDENTITY_JOIN_STATUS="${identity_join_pipe[0]}"
    if [[ "${identity_join_pipe[1]}" -ne 0 ]]; then IDENTITY_JOIN_STATUS=2; fi
  elif [[ -n "$TARGET_PROVIDER" && "$TARGET_PROVIDER" != "declared-type" && "$TARGET_PROVIDER" != "all" && "$TARGET_PROVIDER" != "fixture" ]]; then
    IDENTITY_JOIN_STATUS=2
    echo "FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN provider=$TARGET_PROVIDER fixture=$fixture client=tv complete=false reason=missing_sidecar" | tee -a "$LOG"
  fi
  if [[ "$IDENTITY_JOIN_STATUS" -ne 0 ]]; then IDENTITY_JOIN_FAILURES=$((IDENTITY_JOIN_FAILURES+1)); fi
  python3 "$CHECKPOINT_TOOL" record \
    --checkpoint "$CHECKPOINT" --log "$LOG" --fixture "$fixture" \
    --manifest "$MANIFEST_PATH" --client-root "$TV_ROOT" \
    --provider-scope "$PROVIDER_SCOPE" --stream-scope "$STREAM_SCOPE" \
    --runtime-status "$RUNTIME_STATUS" --collection-status "$ANALYSIS_STATUS" \
    --coverage-status "$COVERAGE_STATUS" --reader-status "$OBSERVED_READER_STATUS"
  if [[ "$RUNTIME_STATUS" -ne 0 || "$ANALYSIS_STATUS" -ne 0 || "$COVERAGE_STATUS" -ne 0 || "$OBSERVED_READER_STATUS" -ne 0 ]]; then
    SOFT_FAILURES=$((SOFT_FAILURES+1))
  fi
  if [[ "$OBSERVED_READER_STATUS" -ne 0 ]]; then READER_FAILURES=$((READER_FAILURES+1)); fi
  echo "FIELD_NATIVE_CORPUS_TV_STATUS fixture=$fixture runtime=$RUNTIME_STATUS collection=$ANALYSIS_STATUS coverage=$COVERAGE_STATUS reader_observed=$OBSERVED_READER_STATUS identity_join=$IDENTITY_JOIN_STATUS blocking=false stream_scope=$STREAM_SCOPE frontend_dir=$FRONT_DIR"
done

# One-at-a-time adaptive fallback. Keep the current emulator boot; only clean
# zero-stream providers advance to another recent title from the same global lane.
export NIAKVIO_TARGET_MANIFEST="$TARGET_MANIFEST"
export NIAKVIO_RESOLVED_MANIFEST_URL="$MANIFEST_URL"
export NIAKVIO_RESOLVED_ALLOW_LOCAL="$ALLOW_LOCAL_MANIFEST"
export NIAKVIO_TV_ROUTE_TIMEOUT_MINUTES="$ROUTE_TIMEOUT_MINUTES"
bash "${NIAKVIO}/scripts/run_native_adaptive_catalog_fallbacks.sh" tv "${FIXTURES[@]}" || SOFT_FAILURES=$((SOFT_FAILURES+1))

for fixture in "${FIXTURES[@]}"; do
  LOG="${WORKSPACE}/tv-native-corpus-${fixture}.log"
  if [[ ! -s "$LOG" ]]; then
    printf 'FIELD_NATIVE_SMOKE_DIAGNOSTIC_PLACEHOLDER client=tv fixture=%s reason=no_route_log\n' "$fixture" > "$LOG"
  fi
done

# Cross-fixture visual fingerprinting is a DIAGNOSTIC on official ADB
# player-result screenshots. It may flag possible content reuse, but can
# neither verify decoding/identity nor grant any publication authority.
if [[ -n "$TARGET_PROVIDER" && "$TARGET_PROVIDER" != "all" && "$TARGET_PROVIDER" != "declared-type" && "$TARGET_PROVIDER" != "fixture" ]]; then
  VISUAL_LOG="$EVIDENCE_ROOT/visual-diagnosis.log"
  if python3 "$NIAKVIO/scripts/native_tv_visual_probe.py" \
      --root "$EVIDENCE_ROOT" --logs-dir "$WORKSPACE" \
      --provider "$TARGET_PROVIDER" --output "$EVIDENCE_ROOT/visual-diagnosis.json" \
      > "$VISUAL_LOG" 2>&1; then
    cat "$VISUAL_LOG"
    # Preserve the bounded/sanitized classification in the exact fixture logs
    # consumed by the Brain (not just in ephemeral workflow stdout).
    # Include adaptive same-provider fixtures actually executed after seeds.
    # Previous code appended the final cross-work finding only to initial
    # FIXTURES; rotated sibling work logs never reached Brain's final pass.
    # Only existing canonical log files WITH their fixture evidence folder
    # receive the same bounded diagnostic marker.
    for visual_log in "$WORKSPACE"/tv-native-corpus-*.log; do
      [[ -f "$visual_log" ]] || continue
      visual_fixture="${visual_log##*/tv-native-corpus-}"
      visual_fixture="${visual_fixture%.log}"
      if [[ "$visual_fixture" =~ ^[a-z0-9][a-z0-9-]{0,80}$ ]] &&
         [[ -d "$EVIDENCE_ROOT/$visual_fixture" ]]; then
        cat "$VISUAL_LOG" >> "$visual_log"
      fi
    done
  else
    echo "FIELD_NATIVE_VISUAL_DIAGNOSIS provider=$TARGET_PROVIDER status=observer_failed proof_authority=false"
  fi
fi

LOGS=("${WORKSPACE}"/tv-native-corpus-*.log)
MATRIX_STATUS=0
MATRIX_FIXTURE_ARGS=()
# A focused request executes only its explicit fixture(s). Retain the
# full all-declared-lanes gate for ordinary and rotating corpus runs.
if [[ ( -n "$TARGET_FIXTURE" && "$TARGET_FIXTURE" != "all" ) || -n "$TARGET_FIXTURES" || "$TARGETED_CANONICAL_FILTER" = "1" ]]; then
  for fixture in "${FIXTURES[@]}"; do
    MATRIX_FIXTURE_ARGS+=(--target-fixture "$fixture")
  done
fi
python3 "$NIAKVIO/scripts/gate_native_declared_provider_matrix.py" \
  --client tv \
  --manifest "$NIAKVIO/$TARGET_MANIFEST" \
  --corpus "$NIAKVIO/.github/triggers/nuvio-client-lab.json" \
  "${MATRIX_FIXTURE_ARGS[@]}" \
  "${LOGS[@]}" || MATRIX_STATUS=$?
SMOKE_STATUS=0
node "$SMOKE_GATE" "${LOGS[@]}" || SMOKE_STATUS=$?
FINAL_STATUS=$SMOKE_STATUS
if [[ "$MATRIX_STATUS" -ne 0 ]]; then FINAL_STATUS=2; fi
if [[ -n "$TARGET_PROVIDER" && "$TARGET_PROVIDER" != "declared-type" && "$TARGET_PROVIDER" != "all" && "$TARGET_PROVIDER" != "fixture" && "$IDENTITY_JOIN_FAILURES" -gt 0 ]]; then FINAL_STATUS=2; fi
READER_STATE=healthy
if [[ "$READER_FAILURES" -gt 0 ]]; then READER_STATE=degraded; fi
echo "FIELD_NATIVE_CORPUS_TV_SUITE_STATUS status=$FINAL_STATUS soft_failures=$SOFT_FAILURES reader_state=$READER_STATE reader_failures=$READER_FAILURES identity_join_failures=$IDENTITY_JOIN_FAILURES matrix_status=$MATRIX_STATUS fixtures=${#FIXTURES[@]} clients=1 provider=${TARGET_PROVIDER:-all} configured_acceptance_provider_scope=$CONFIGURED_ACCEPTANCE_PROVIDER_SCOPE manifest=$TARGET_MANIFEST gate=production_player_plus_exact_identity_join evidence_root=$EVIDENCE_ROOT"
exit "$FINAL_STATUS"
