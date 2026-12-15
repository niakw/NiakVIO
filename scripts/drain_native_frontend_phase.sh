#!/usr/bin/env bash
# Drain a real logged frontend phase before terminating the live ADB watcher.
# A marker alone never grants media, identity, audio/UI or publication authority.
set -euo pipefail
CLIENT="${1:-}"
BACKEND_LOG="${2:-}"
FRONTEND_LOG="${3:-}"
WATCH_PID="${4:-}"
MAX_SECONDS="${5:-12}"
TERMINAL_WATCH_LOG="${6:-}"
if [[ "$CLIENT" != "tv" && "$CLIENT" != "mobile" ]] ||
   [[ -z "$BACKEND_LOG" || -z "$FRONTEND_LOG" ]] ||
   ! [[ "$WATCH_PID" =~ ^[1-9][0-9]*$ ]] ||
   ! [[ "$MAX_SECONDS" =~ ^[1-9][0-9]*$ ]] || (( MAX_SECONDS > 20 )); then
  echo "FIELD_NATIVE_FRONTEND_DRAIN status=invalid_arguments proof_authority=false" >&2
  exit 2
fi
if [[ ! -f "$BACKEND_LOG" || ! -f "$FRONTEND_LOG" ]]; then
  echo "FIELD_NATIVE_FRONTEND_DRAIN client=$CLIENT status=missing_log proof_authority=false"
  exit 0
fi
if ! grep -Fq "FIELD_NATIVE_CORPUS_END client=$CLIENT " "$BACKEND_LOG"; then
  echo "FIELD_NATIVE_FRONTEND_DRAIN client=$CLIENT status=no_backend_terminal proof_authority=false"
  exit 0
fi
# Live logcat and screencap are independent; the watcher can be busy on an
# earlier player-result image when Gradle returns. Wait for its own genuine
# frontend receipt, not for an inferred end or a synthetic screenshot.
for ((attempt=0;attempt<MAX_SECONDS*10;attempt++)); do
  if grep -Fq "FIELD_NATIVE_FRONTEND_CAPTURE client=$CLIENT phase=corpus-end screenshot=" "$FRONTEND_LOG"; then
    echo "FIELD_NATIVE_FRONTEND_DRAIN client=$CLIENT status=observed phase=corpus-end source=primary_watcher frontend_capture=true proof_authority=false"
    exit 0
  fi
  # The dedicated terminal watcher captures a second REAL screenshot on the
  # exact backend CORPUS_END, without competing for the earlier phase queue.
  # Its receipt is never inferred from the backend marker alone.
  if [[ -n "$TERMINAL_WATCH_LOG" && -f "$TERMINAL_WATCH_LOG" ]] &&
     grep -Fq "FIELD_NATIVE_FRONTEND_CAPTURE client=$CLIENT phase=corpus-end screenshot=" "$TERMINAL_WATCH_LOG"; then
    echo "FIELD_NATIVE_FRONTEND_DRAIN client=$CLIENT status=observed phase=corpus-end source=terminal_watcher frontend_capture=true proof_authority=false"
    exit 0
  fi
  if ! kill -0 "$WATCH_PID" 2>/dev/null; then
    echo "FIELD_NATIVE_FRONTEND_DRAIN client=$CLIENT status=missing reason=watcher_exited proof_authority=false"
    exit 0
  fi
  sleep 0.1
done
echo "FIELD_NATIVE_FRONTEND_DRAIN client=$CLIENT status=missing reason=capture_not_observed_before_deadline proof_authority=false"
exit 0
