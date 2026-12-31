#!/usr/bin/env bash
set -u

FIXTURE="${1:?fixture required}"
PROVIDER_FILE="${2:?provider file required}"
STREAM_SCOPE="${3:-2}"
WORKSPACE="${GITHUB_WORKSPACE:?}"
NIAKVIO="${WORKSPACE}/niakvio"
TV_ROOT="${WORKSPACE}/nuvio-tv"
TARGET_MANIFEST="${NIAKVIO_TARGET_MANIFEST:-manifest.json}"
TEST_SOURCE="${TV_ROOT}/app/src/androidTest/java/com/nuvio/tv/core/plugin/NiakvioNativeCorpusTvTest.kt"
RESTAGE="${NIAKVIO}/scripts/restage_native_corpus_client.py"
REQUEST_CONTRACT="${NIAKVIO}/scripts/augment_native_corpus_request_contract.py"
PROVIDER_LOADING="${NIAKVIO}/scripts/augment_native_provider_loading_compat.py"
TV_HILT_FINALIZER="${NIAKVIO}/scripts/finalize_native_tv_test_entrypoint.py"
FRONTEND_CAPTURE="${NIAKVIO}/scripts/capture_native_device_frontend.sh"
FRONTEND_WATCHER="${NIAKVIO}/scripts/watch_native_device_frontend.sh"
MANIFEST_URL="${NIAKVIO_RESOLVED_MANIFEST_URL:?resolved manifest URL required}"
ALLOW_LOCAL_MANIFEST="${NIAKVIO_RESOLVED_ALLOW_LOCAL:-0}"
ROUTE_TIMEOUT_MINUTES="${NIAKVIO_TV_ROUTE_TIMEOUT_MINUTES:-45}"
PROVIDER_LOADING_URL_ARGS=()
if [[ "$ALLOW_LOCAL_MANIFEST" = "1" ]]; then PROVIDER_LOADING_URL_ARGS+=(--allow-local-lab-url); fi

python3 "$RESTAGE" tv --fixture "$FIXTURE" --workspace "$WORKSPACE" --provider-file "$PROVIDER_FILE" --player-probes 1 --manifest "$TARGET_MANIFEST" || exit $?
# BEGIN bounded source-pinned adaptive player policy: target ID + exactly one provider.
ADAPTIVE_TARGET="$(printenv NIAKVIO_TARGET_PROVIDER || true)"
ADAPTIVE_PROVIDER_COUNT="$(grep -cve '^$' "$PROVIDER_FILE" || true)"
DISABLE_PLAYER_PROBES=1
TARGETED=false
if [[ "$ADAPTIVE_PROVIDER_COUNT" = "1" && -n "$ADAPTIVE_TARGET" && "$ADAPTIVE_TARGET" != "all" && "$ADAPTIVE_TARGET" != "declared-type" && "$ADAPTIVE_TARGET" != "fixture" ]] \
    && grep -Fxiq -- "$ADAPTIVE_TARGET" "$PROVIDER_FILE"; then
  DISABLE_PLAYER_PROBES=0
  TARGETED=true
fi
# END bounded adaptive player policy.
echo "FIELD_NATIVE_ADAPTIVE_PLAYER_POLICY client=tv fixture=$FIXTURE provider_count=$ADAPTIVE_PROVIDER_COUNT targeted=$TARGETED player_probes_enabled=$((1-DISABLE_PLAYER_PROBES)) max_player_probes=1 publication_authority=false"
NIAKVIO_NATIVE_DISABLE_PLAYER_PROBES="$DISABLE_PLAYER_PROBES" python3 "$REQUEST_CONTRACT" tv --fixture "$FIXTURE" --manifest "$TARGET_MANIFEST" --source "$TEST_SOURCE" || exit $?
python3 "$PROVIDER_LOADING" tv --manifest "$TARGET_MANIFEST" --manifest-url "$MANIFEST_URL" --source "$TEST_SOURCE" "${PROVIDER_LOADING_URL_ARGS[@]}" || exit $?
python3 "$TV_HILT_FINALIZER" "$TEST_SOURCE" || exit $?

EVIDENCE_ROOT="${WORKSPACE}/native-evidence/tv"
FRONT_DIR="${EVIDENCE_ROOT}/${FIXTURE}"
FRONT_LOG="${WORKSPACE}/tv-native-frontend-${FIXTURE}.log"
GRADLE_LOG="${FRONT_DIR}/gradle.log"
LOG="${WORKSPACE}/tv-native-corpus-${FIXTURE}.log"
mkdir -p "$FRONT_DIR"
rm -f "$FRONT_LOG" "$GRADLE_LOG" "$LOG"
TARGET_PROVIDER="$ADAPTIVE_TARGET"
SOURCE_SHA="$(git -C "$NIAKVIO" rev-parse HEAD)"
IDENTITY_FILE="$FRONT_DIR/provider-identity.json"
IDENTITY_STATUS=0
# The official fallback loads published bytes. Compare against Git at the
# source SHA, not a local candidate; preserve explicitly local-lab semantics.
IDENTITY_SNAPSHOT_ARGS=()
if [[ "$ALLOW_LOCAL_MANIFEST" != "1" ]]; then
  IDENTITY_SNAPSHOT_ARGS+=(--published-source-snapshot true)
fi
# Single targeted provider policy owns both playback and identity.
if [[ "$TARGETED" == true ]]; then
  node "$NIAKVIO/scripts/native_provider_identity_sidecar.cjs" \
    --root "$NIAKVIO" --manifest "$TARGET_MANIFEST" \
    --provider "$TARGET_PROVIDER" --fixture "$FIXTURE" \
    --source-sha "$SOURCE_SHA" --output "$IDENTITY_FILE" \
    "${IDENTITY_SNAPSHOT_ARGS[@]}" || IDENTITY_STATUS=$?
else
  rm -f "$IDENTITY_FILE"
fi
LIVE_EXPORT_PID=""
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
if [[ "$TARGETED" == true ]]; then
  export_wait=$((ROUTE_TIMEOUT_MINUTES * 60 + 120))
  (( export_wait > 3600 )) && export_wait=3600
  bash "$NIAKVIO/scripts/export_native_player_live_frames.sh" "$LOG" "$FIXTURE" "$FRONT_DIR" "$export_wait" > "$FRONT_DIR/player-live-export.log" 2>&1 &
  LIVE_EXPORT_PID=$!
fi
RUNTIME_STATUS=0
RUNTIME_GUARD_ACTIVE=false
if grep -Fq "NIAKVIO_TV_POST_FETCH_TIMEOUT_GUARD_V1" "${TV_ROOT:-}/app/src/full/java/com/nuvio/tv/core/plugin/PluginRuntime.kt" 2>/dev/null; then
  RUNTIME_GUARD_ACTIVE=true
fi
# A confirmed single-provider fallback must not execute unrelated
# official Android instrumentation benchmarks/stress tests.
GRADLE_TEST_CLASS_ARGS=()
if [[ "$TARGETED" == true ]]; then
  GRADLE_TEST_CLASS_ARGS=("-Pandroid.testInstrumentationRunnerArguments.class=com.nuvio.tv.core.plugin.NiakvioNativeCorpusTvTest")
fi
echo "FIELD_NATIVE_TV_INSTRUMENTATION_SCOPE class_only=$([[ ${#GRADLE_TEST_CLASS_ARGS[@]} -gt 0 ]] && echo true || echo false) official_client_unmodified=$([[ "${RUNTIME_GUARD_ACTIVE:-false}" = true ]] && echo false || echo true) diagnostic_post_fetch_timeout_guard=${RUNTIME_GUARD_ACTIVE:-false} full_niakvio_test_class=true"
timeout --signal=TERM --kill-after=2m "${ROUTE_TIMEOUT_MINUTES}m" "$TV_ROOT/gradlew" -p "$TV_ROOT" :app:connectedFullDebugAndroidTest "${GRADLE_TEST_CLASS_ARGS[@]}" --console=plain --max-workers=1 2>&1 | tee "$GRADLE_LOG"
RUNTIME_STATUS=${PIPESTATUS[0]}
sleep 1
if [[ -n "$LIVE_EXPORT_PID" ]]; then
  sleep 1
  kill "$LIVE_EXPORT_PID" 2>/dev/null || true
  wait "$LIVE_EXPORT_PID" 2>/dev/null || true
fi
# Gradle's terminal log can outrun synchronous screenshot collection. Only
# the real watcher receipt, never an inferred marker, satisfies this drain.
bash "$NIAKVIO/scripts/drain_native_frontend_phase.sh" tv "$LOG" "$FRONT_LOG" "$WATCH_PID" 12
kill "$WATCH_PID" 2>/dev/null || true
wait "$WATCH_PID" 2>/dev/null || true
kill "$LOGCAT_PID" 2>/dev/null || true
wait "$LOGCAT_PID" 2>/dev/null || true
echo "FIELD_NATIVE_EVIDENCE_INSTRUMENTED client=tv adaptive_fallback=true player_probe=$((1-DISABLE_PLAYER_PROBES))" | tee -a "$LOG"
cat "$FRONT_LOG" >> "$LOG" 2>/dev/null || true
if [[ "$TARGETED" == true ]]; then
  [[ ! -s "$FRONT_DIR/player-live-export.log" ]] || cat "$FRONT_DIR/player-live-export.log" >> "$LOG"
  bash "$NIAKVIO/scripts/export_native_player_live_frames.sh" "$LOG" "$FIXTURE" "$FRONT_DIR" 0 | tee -a "$LOG"
  frames=0
  for frame in 0 1; do
    if python3 - "$FRONT_DIR/official-player-live-$frame.png" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1])
try:
    with p.open('rb') as f: magic=f.read(8)
    valid=magic==bytes((137,80,78,71,13,10,26,10)) and p.stat().st_size>=4096
except OSError: valid=False
raise SystemExit(0 if valid else 1)
PY
    then frames=$((frames+1)); fi
  done
  echo "FIELD_NATIVE_PLAYER_VISIBLE_ARTIFACT client=tv fixture=$FIXTURE frames=$frames source=inside_production_player proof_authority=false" | tee -a "$LOG"
  # SurfaceView buffer provenance requires an exact official in-activity
  # PixelCopy receipt AND CRC-validated private PNG export. A black window
  # screenshot alone is not a verdict on a hardware video surface.
  python3 "$NIAKVIO/scripts/native_tv_surface_ownership.py" \
    --log "$LOG" --folder "$FRONT_DIR" --fixture "$FIXTURE" | tee -a "$LOG"
  timeout --signal=TERM --kill-after=3s 15s adb logcat -d -v brief 2>/dev/null \
    | python3 -u "$NIAKVIO/scripts/sanitize_native_plugin_console.py" \
      --client tv --provider "$TARGET_PROVIDER" --fixture "$FIXTURE" >> "$LOG" \
    || echo "FIELD_NATIVE_QUICKJS_DIAGNOSTIC_SUMMARY client=tv fixture=$FIXTURE events=0 status=collector_failed raw_content_logged=false phases=call:0,result:0,error:0,missing_export:0 blocking_stage=collector_failed timeout_origin=none" >> "$LOG"
fi
# The normal suite emits a bounded Node enriched/minimal differential before
# Brain diagnosis. Adaptive fixtures use this separate runner; without the
# same sidecar-to-log bridge their real Node observations silently disappear.
# Emit only for the exact targeted provider and source-pinned sidecar. Never
# expose URLs, signed query tokens, stream fingerprints or raw exceptions.
if [[ "$TARGETED" == true && -s "$IDENTITY_FILE" ]]; then
  python3 "$NIAKVIO/scripts/emit_native_node_context_marker.py" \
    --sidecar "$IDENTITY_FILE" --provider "${TARGET_PROVIDER,,}" \
    --fixture "$FIXTURE" --source-sha "$SOURCE_SHA" | tee -a "$LOG"
fi
ANALYSIS_STATUS=0
node "$NIAKVIO/scripts/analyze_native_corpus_collection.cjs" "$FIXTURE" "$LOG" || ANALYSIS_STATUS=$?
READER_STATUS=0
node "$NIAKVIO/scripts/gate_native_reader_result.cjs" "$LOG" || READER_STATUS=$?
if [[ "$TARGETED" == true ]]; then
  python3 "$NIAKVIO/scripts/native_gradle_environment_probe.py" \
    --gradle-log "$GRADLE_LOG" --fixture-log "$LOG" \
    --fixture "$FIXTURE" --provider "${TARGET_PROVIDER,,}" \
    --runtime-status "$RUNTIME_STATUS" | tee -a "$LOG"
fi
IDENTITY_JOIN_STATUS=0
if [[ "$TARGETED" == true ]]; then
  if [[ -s "$IDENTITY_FILE" ]]; then
    node "$NIAKVIO/scripts/gate_native_identity_playback_join.cjs" \
      --sidecar "$IDENTITY_FILE" --log "$LOG" --client tv \
      --provider "$TARGET_PROVIDER" --fixture "$FIXTURE" --source-sha "$SOURCE_SHA" \
      2>&1 | tee -a "$LOG"
    identity_join_pipe=("${PIPESTATUS[@]}")
    IDENTITY_JOIN_STATUS="${identity_join_pipe[0]}"
    if [[ "${identity_join_pipe[1]}" -ne 0 ]]; then IDENTITY_JOIN_STATUS=2; fi
  else
    IDENTITY_JOIN_STATUS=2
    echo "FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN provider=$TARGET_PROVIDER fixture=$FIXTURE client=tv complete=false reason=missing_rotated_sidecar" | tee -a "$LOG"
  fi
fi
echo "FIELD_NATIVE_ADAPTIVE_EVIDENCE client=tv fixture=$FIXTURE runtime=$RUNTIME_STATUS collection=$ANALYSIS_STATUS reader=$READER_STATUS identity_join=$IDENTITY_JOIN_STATUS native_decoded_unverified=true publication_authority=false" | tee -a "$LOG"
echo "FIELD_NATIVE_ADAPTIVE_FALLBACK client=tv fixture=$FIXTURE providers=$ADAPTIVE_PROVIDER_COUNT runtime=$RUNTIME_STATUS player_probe=$((1-DISABLE_PLAYER_PROBES))" | tee -a "$LOG"
if [[ "$RUNTIME_STATUS" -ne 0 ]]; then exit "$RUNTIME_STATUS"; fi
if [[ "$ANALYSIS_STATUS" -ne 0 || "$READER_STATUS" -ne 0 || "$IDENTITY_JOIN_STATUS" -ne 0 ]]; then exit 2; fi
exit 0