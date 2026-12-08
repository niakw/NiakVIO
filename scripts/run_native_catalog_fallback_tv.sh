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
# Permit one native player only on a single explicitly targeted clean-miss provider.
# Preserve the old extraction-only behavior for wide/global discovery.
ADAPTIVE_TARGET="$(printenv NIAKVIO_TARGET_PROVIDER || true)"
ADAPTIVE_PROVIDER_COUNT="$(grep -cve '^
python3 "$PROVIDER_LOADING" tv --manifest "$TARGET_MANIFEST" --manifest-url "$MANIFEST_URL" --source "$TEST_SOURCE" "${PROVIDER_LOADING_URL_ARGS[@]}" || exit $?
python3 "$TV_HILT_FINALIZER" "$TEST_SOURCE" || exit $?

EVIDENCE_ROOT="${WORKSPACE}/native-evidence/tv"
FRONT_DIR="${EVIDENCE_ROOT}/${FIXTURE}"
FRONT_LOG="${WORKSPACE}/tv-native-frontend-${FIXTURE}.log"
GRADLE_LOG="${FRONT_DIR}/gradle.log"
LOG="${WORKSPACE}/tv-native-corpus-${FIXTURE}.log"
mkdir -p "$FRONT_DIR"
rm -f "$FRONT_LOG" "$GRADLE_LOG" "$LOG"
TARGET_PROVIDER="$(printenv NIAKVIO_TARGET_PROVIDER || true)"
SOURCE_SHA="$(git -C "$NIAKVIO" rev-parse HEAD)"
IDENTITY_FILE="$FRONT_DIR/provider-identity.json"
TARGETED=false
IDENTITY_STATUS=0
# A rotated candidate requires a sidecar on its OWN fixture/source bytes.
if [[ -n "$TARGET_PROVIDER" && "$TARGET_PROVIDER" != "all" && "$TARGET_PROVIDER" != "declared-type" && "$TARGET_PROVIDER" != "fixture" ]] \
  && grep -Fxiq -- "$TARGET_PROVIDER" "$PROVIDER_FILE"; then
  TARGETED=true
  node "$NIAKVIO/scripts/native_provider_identity_sidecar.cjs" \
    --root "$NIAKVIO" --manifest "$TARGET_MANIFEST" \
    --provider "$TARGET_PROVIDER" --fixture "$FIXTURE" \
    --source-sha "$SOURCE_SHA" --output "$IDENTITY_FILE" || IDENTITY_STATUS=$?
else
  rm -f "$IDENTITY_FILE"
fi
LIVE_EXPORT_PID=""
adb logcat -c || true
# Save only structured official test events. Raw runtime/provider logcat
# can contain API credentials and signed media URLs; transient console
# diagnostics have a separate, enum-only sanitizer.
adb logcat -v brief NiakvioCorpus:V NiakvioEvidence:V '*:S' > >(tee "$LOG") 2>&1 &
LOGCAT_PID=$!
bash "$FRONTEND_WATCHER" tv "$FRONT_DIR" "$FRONTEND_CAPTURE" > >(tee "$FRONT_LOG") 2>&1 &
WATCH_PID=$!
if [[ "$TARGETED" == true ]]; then
  export_wait=$((ROUTE_TIMEOUT_MINUTES * 60 + 120))
  (( export_wait > 3600 )) && export_wait=3600
  bash "$NIAKVIO/scripts/export_native_player_live_frames.sh" "$LOG" "$FIXTURE" "$FRONT_DIR" "$export_wait" > "$FRONT_DIR/player-live-export.log" 2>&1 &
  LIVE_EXPORT_PID=$!
fi
RUNTIME_STATUS=0
timeout --signal=TERM --kill-after=2m "${ROUTE_TIMEOUT_MINUTES}m" "$TV_ROOT/gradlew" -p "$TV_ROOT" :app:connectedFullDebugAndroidTest --console=plain --max-workers=1 2>&1 | tee "$GRADLE_LOG"
RUNTIME_STATUS=${PIPESTATUS[0]}
sleep 1
if [[ -n "$LIVE_EXPORT_PID" ]]; then
  sleep 1
  kill "$LIVE_EXPORT_PID" 2>/dev/null || true
  wait "$LIVE_EXPORT_PID" 2>/dev/null || true
fi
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
  timeout --signal=TERM --kill-after=3s 15s adb logcat -d -v brief 2>/dev/null \
    | python3 -u "$NIAKVIO/scripts/sanitize_native_plugin_console.py" \
      --client tv --provider "$TARGET_PROVIDER" --fixture "$FIXTURE" >> "$LOG" \
    || echo "FIELD_NATIVE_QUICKJS_DIAGNOSTIC_SUMMARY client=tv fixture=$FIXTURE events=0 status=collector_failed raw_content_logged=false" >> "$LOG"
fi
ANALYSIS_STATUS=0
node "$NIAKVIO/scripts/analyze_native_corpus_collection.cjs" "$FIXTURE" "$LOG" || ANALYSIS_STATUS=$?
READER_STATUS=0
node "$NIAKVIO/scripts/gate_native_reader_result.cjs" "$LOG" || READER_STATUS=$?
IDENTITY_JOIN_STATUS=0
if [[ "$TARGETED" == true ]]; then
  if [[ -s "$IDENTITY_FILE" ]]; then
    node "$NIAKVIO/scripts/gate_native_identity_playback_join.cjs" \
      --sidecar "$IDENTITY_FILE" --log "$LOG" --client tv \
      --provider "$TARGET_PROVIDER" --fixture "$FIXTURE" --source-sha "$SOURCE_SHA" \
      || IDENTITY_JOIN_STATUS=$?
  else
    IDENTITY_JOIN_STATUS=2
    echo "FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN provider=$TARGET_PROVIDER fixture=$FIXTURE complete=false reason=missing_rotated_sidecar" | tee -a "$LOG"
  fi
fi
echo "FIELD_NATIVE_ADAPTIVE_EVIDENCE client=tv fixture=$FIXTURE runtime=$RUNTIME_STATUS collection=$ANALYSIS_STATUS reader=$READER_STATUS identity_join=$IDENTITY_JOIN_STATUS native_decoded_unverified=true publication_authority=false" | tee -a "$LOG"
provider_count="$(wc -l < "$PROVIDER_FILE")"
echo "FIELD_NATIVE_ADAPTIVE_FALLBACK client=tv fixture=$FIXTURE providers=$provider_count runtime=$RUNTIME_STATUS player_probe=$((1-DISABLE_PLAYER_PROBES))" | tee -a "$LOG"
if [[ "$RUNTIME_STATUS" -ne 0 ]]; then exit "$RUNTIME_STATUS"; fi
if [[ "$ANALYSIS_STATUS" -ne 0 || "$READER_STATUS" -ne 0 || "$IDENTITY_JOIN_STATUS" -ne 0 ]]; then exit 2; fi
exit 0 "$PROVIDER_FILE" || true)"
DISABLE_PLAYER_PROBES=1
if [[ "$ADAPTIVE_PROVIDER_COUNT" = "1" && -n "$ADAPTIVE_TARGET" && "$ADAPTIVE_TARGET" != "all" && "$ADAPTIVE_TARGET" != "declared-type" && "$ADAPTIVE_TARGET" != "fixture" ]] \
    && grep -Fxiq -- "$ADAPTIVE_TARGET" "$PROVIDER_FILE"; then
  DISABLE_PLAYER_PROBES=0
fi
NIAKVIO_NATIVE_DISABLE_PLAYER_PROBES="$DISABLE_PLAYER_PROBES" python3 "$REQUEST_CONTRACT" tv --fixture "$FIXTURE" --manifest "$TARGET_MANIFEST" --source "$TEST_SOURCE" || exit $?
echo "FIELD_NATIVE_ADAPTIVE_PLAYER_POLICY client=tv fixture=$FIXTURE providers=$ADAPTIVE_PROVIDER_COUNT player_probes_enabled=$((1-DISABLE_PLAYER_PROBES)) max_player_probes=1 publication_authority=false"
python3 "$PROVIDER_LOADING" tv --manifest "$TARGET_MANIFEST" --manifest-url "$MANIFEST_URL" --source "$TEST_SOURCE" "${PROVIDER_LOADING_URL_ARGS[@]}" || exit $?
python3 "$TV_HILT_FINALIZER" "$TEST_SOURCE" || exit $?

EVIDENCE_ROOT="${WORKSPACE}/native-evidence/tv"
FRONT_DIR="${EVIDENCE_ROOT}/${FIXTURE}"
FRONT_LOG="${WORKSPACE}/tv-native-frontend-${FIXTURE}.log"
GRADLE_LOG="${FRONT_DIR}/gradle.log"
LOG="${WORKSPACE}/tv-native-corpus-${FIXTURE}.log"
mkdir -p "$FRONT_DIR"
rm -f "$FRONT_LOG" "$GRADLE_LOG" "$LOG"
TARGET_PROVIDER="$(printenv NIAKVIO_TARGET_PROVIDER || true)"
SOURCE_SHA="$(git -C "$NIAKVIO" rev-parse HEAD)"
IDENTITY_FILE="$FRONT_DIR/provider-identity.json"
TARGETED=false
IDENTITY_STATUS=0
# A rotated candidate requires a sidecar on its OWN fixture/source bytes.
if [[ -n "$TARGET_PROVIDER" && "$TARGET_PROVIDER" != "all" && "$TARGET_PROVIDER" != "declared-type" && "$TARGET_PROVIDER" != "fixture" ]] \
  && grep -Fxiq -- "$TARGET_PROVIDER" "$PROVIDER_FILE"; then
  TARGETED=true
  node "$NIAKVIO/scripts/native_provider_identity_sidecar.cjs" \
    --root "$NIAKVIO" --manifest "$TARGET_MANIFEST" \
    --provider "$TARGET_PROVIDER" --fixture "$FIXTURE" \
    --source-sha "$SOURCE_SHA" --output "$IDENTITY_FILE" || IDENTITY_STATUS=$?
else
  rm -f "$IDENTITY_FILE"
fi
LIVE_EXPORT_PID=""
adb logcat -c || true
# Save only structured official test events. Raw runtime/provider logcat
# can contain API credentials and signed media URLs; transient console
# diagnostics have a separate, enum-only sanitizer.
adb logcat -v brief NiakvioCorpus:V NiakvioEvidence:V '*:S' > >(tee "$LOG") 2>&1 &
LOGCAT_PID=$!
bash "$FRONTEND_WATCHER" tv "$FRONT_DIR" "$FRONTEND_CAPTURE" > >(tee "$FRONT_LOG") 2>&1 &
WATCH_PID=$!
if [[ "$TARGETED" == true ]]; then
  export_wait=$((ROUTE_TIMEOUT_MINUTES * 60 + 120))
  (( export_wait > 3600 )) && export_wait=3600
  bash "$NIAKVIO/scripts/export_native_player_live_frames.sh" "$LOG" "$FIXTURE" "$FRONT_DIR" "$export_wait" > "$FRONT_DIR/player-live-export.log" 2>&1 &
  LIVE_EXPORT_PID=$!
fi
RUNTIME_STATUS=0
timeout --signal=TERM --kill-after=2m "${ROUTE_TIMEOUT_MINUTES}m" "$TV_ROOT/gradlew" -p "$TV_ROOT" :app:connectedFullDebugAndroidTest --console=plain --max-workers=1 2>&1 | tee "$GRADLE_LOG"
RUNTIME_STATUS=${PIPESTATUS[0]}
sleep 1
if [[ -n "$LIVE_EXPORT_PID" ]]; then
  sleep 1
  kill "$LIVE_EXPORT_PID" 2>/dev/null || true
  wait "$LIVE_EXPORT_PID" 2>/dev/null || true
fi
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
  timeout --signal=TERM --kill-after=3s 15s adb logcat -d -v brief 2>/dev/null \
    | python3 -u "$NIAKVIO/scripts/sanitize_native_plugin_console.py" \
      --client tv --provider "$TARGET_PROVIDER" --fixture "$FIXTURE" >> "$LOG" \
    || echo "FIELD_NATIVE_QUICKJS_DIAGNOSTIC_SUMMARY client=tv fixture=$FIXTURE events=0 status=collector_failed raw_content_logged=false" >> "$LOG"
fi
ANALYSIS_STATUS=0
node "$NIAKVIO/scripts/analyze_native_corpus_collection.cjs" "$FIXTURE" "$LOG" || ANALYSIS_STATUS=$?
READER_STATUS=0
node "$NIAKVIO/scripts/gate_native_reader_result.cjs" "$LOG" || READER_STATUS=$?
IDENTITY_JOIN_STATUS=0
if [[ "$TARGETED" == true ]]; then
  if [[ -s "$IDENTITY_FILE" ]]; then
    node "$NIAKVIO/scripts/gate_native_identity_playback_join.cjs" \
      --sidecar "$IDENTITY_FILE" --log "$LOG" --client tv \
      --provider "$TARGET_PROVIDER" --fixture "$FIXTURE" --source-sha "$SOURCE_SHA" \
      || IDENTITY_JOIN_STATUS=$?
  else
    IDENTITY_JOIN_STATUS=2
    echo "FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN provider=$TARGET_PROVIDER fixture=$FIXTURE complete=false reason=missing_rotated_sidecar" | tee -a "$LOG"
  fi
fi
echo "FIELD_NATIVE_ADAPTIVE_EVIDENCE client=tv fixture=$FIXTURE runtime=$RUNTIME_STATUS collection=$ANALYSIS_STATUS reader=$READER_STATUS identity_join=$IDENTITY_JOIN_STATUS native_decoded_unverified=true publication_authority=false" | tee -a "$LOG"
provider_count="$(wc -l < "$PROVIDER_FILE")"
echo "FIELD_NATIVE_ADAPTIVE_FALLBACK client=tv fixture=$FIXTURE providers=$provider_count runtime=$RUNTIME_STATUS player_probe=$((1-DISABLE_PLAYER_PROBES))" | tee -a "$LOG"
if [[ "$RUNTIME_STATUS" -ne 0 ]]; then exit "$RUNTIME_STATUS"; fi
if [[ "$ANALYSIS_STATUS" -ne 0 || "$READER_STATUS" -ne 0 || "$IDENTITY_JOIN_STATUS" -ne 0 ]]; then exit 2; fi
exit 0