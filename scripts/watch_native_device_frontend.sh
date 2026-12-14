#!/usr/bin/env bash
set -euo pipefail

CLIENT="${1:?client required}"
OUT_DIR="${2:?output directory required}"
CAPTURE="${3:?capture script required}"
mkdir -p "$OUT_DIR"

declare -A SEEN=()

capture_once() {
  local phase="$1"
  if [[ -n "${SEEN[$phase]:-}" ]]; then return 0; fi
  SEEN[$phase]=1
  bash "$CAPTURE" "$CLIENT" "$phase" "$OUT_DIR" || {
    echo "FIELD_NATIVE_FRONTEND_ERROR client=$CLIENT phase=$phase reason=capture_failed"
    return 0
  }
}

capture_http_terminal() {
  local scope="$1"
  # One canonical screenshot is enough. The completeness reader still accepts the
  # historical *-http-response alias when consuming older artifacts, but creating
  # both snapshots doubles synchronous ADB work and can backlog current logcat.
  capture_once "${scope}-http-terminal"
}

# Watch only NiakVIO's structured/sanitized tags. Official client debug tags may
# contain raw provider URLs; they are not needed because every phase marker below
# is emitted explicitly through NiakvioCorpus/NiakvioEvidence.
BACKEND_LOG="${4:-}"
# Use the same already-sanitized live log read by Brain. A second independent
# logcat subscriber lost the official CORPUS_END in Purstream #49403029565.
# Only a real captured frame can produce FIELD_NATIVE_FRONTEND_CAPTURE.
if [[ -n "$BACKEND_LOG" ]]; then
  SOURCE=(tail -n +1 --follow=name --retry --sleep-interval=0.1 -- "$BACKEND_LOG")
else
  SOURCE=(adb logcat -v brief -s NiakvioCorpus:I NiakvioEvidence:I '*:S')
fi
"${SOURCE[@]}" | while IFS= read -r line; do
  case "$line" in
    *FIELD_NATIVE_UI_LAUNCHED*) capture_once "ui-launched" ;;
    *FIELD_NATIVE_REPOSITORY_LOAD_BEGIN*) capture_once "repository-load" ;;
    *FIELD_NATIVE_REPOSITORY_HTTP_REQUEST*) capture_once "repository-http-request" ;;
    *FIELD_NATIVE_REPOSITORY_HTTP_RESPONSE*|*FIELD_NATIVE_REPOSITORY_HTTP_ERROR*) capture_http_terminal "repository" ;;
    *FIELD_NATIVE_REPOSITORY_LOAD_RESULT*) capture_once "repository-loaded" ;;
    *FIELD_NATIVE_REPOSITORY_LOAD_ERROR*) capture_once "repository-load-error" ;;
    *FIELD_NATIVE_PROVIDER_LOAD_RESULT*|*FIELD_NATIVE_PROVIDER_LOAD_ERROR*|*FIELD_NATIVE_PROVIDER_LOAD_SKIPPED*) capture_once "provider-load-state" ;;
    *FIELD_NATIVE_CORPUS_BEGIN*) capture_once "corpus-begin" ;;
    *FIELD_NATIVE_PROVIDER_BEGIN*) capture_once "provider-loading" ;;
    *FIELD_NATIVE_HTTP_REQUEST*) capture_once "provider-http-request" ;;
    *FIELD_NATIVE_HTTP_RESPONSE*|*FIELD_NATIVE_HTTP_ERROR*) capture_http_terminal "provider" ;;
    *FIELD_NATIVE_RESULT*) capture_once "provider-result" ;;
    # Candidate-only marker arrives while the real player activity is open.
    *FIELD_NATIVE_PLAYER_VISUAL_READY*) capture_once "player-visible" ;;
    *FIELD_NATIVE_PLAYER_BEGIN*) capture_once "player-start" ;;
    # Require the exact terminal marker followed by a space. The previous
    # wildcard matched FIELD_NATIVE_PLAYER_ENTRY / _BEGIN and captured the
    # splash/login screen before the official player's terminal result.
    *"FIELD_NATIVE_PLAYER "*) capture_once "player-result" ;;
    *FIELD_NATIVE_ERROR*) capture_once "provider-error" ;;
    *FIELD_NATIVE_CORPUS_END*) capture_once "corpus-end" ;;
    *) ;;
  esac
done
