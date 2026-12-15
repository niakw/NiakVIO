#!/usr/bin/env bash
# Independent, exact-fixture corpus-end screenshot witness.
# The ordinary frontend watcher can be busy on older synchronous ADB captures.
# This watcher reads the SAME sanitized log but does no earlier ADB work.
# A screenshot receipt is emitted only after a real matching backend terminal.
set -euo pipefail

CLIENT="${1:?client required}"
LOG="${2:?sanitized corpus log required}"
FIXTURE="${3:?exact fixture required}"
OUT_DIR="${4:?output folder required}"
CAPTURE="${5:?real frontend capture script required}"
[[ "$CLIENT" == tv || "$CLIENT" == mobile ]] || exit 2
[[ "$FIXTURE" =~ ^[a-z0-9][a-z0-9-]{0,95}$ ]] || exit 2
mkdir -p "$OUT_DIR"

# Read only the sanitized suite log; no extra ADB/logcat subscription.
# A single shell-owned file descriptor also avoids an orphan tail subprocess
# when the bounded TV suite stops this watcher after a failed Gradle task.
while [[ ! -f "$LOG" ]]; do sleep 0.1; done
exec 3< "$LOG"
while :; do
  if ! IFS= read -r line <&3; then
    sleep 0.1
    continue
  fi
  case "$line" in
    *"FIELD_NATIVE_CORPUS_END client=$CLIENT fixture=$FIXTURE "*)
      # A successful capture emits the existing truthful
      # FIELD_NATIVE_FRONTEND_CAPTURE phase=corpus-end marker. Never
      # synthesize that receipt on ADB failure or backend timeout.
      if ! bash "$CAPTURE" "$CLIENT" corpus-end "$OUT_DIR"; then
        echo "FIELD_NATIVE_FRONTEND_ERROR client=$CLIENT phase=corpus-end reason=terminal_capture_failed"
      fi
      break
      ;;
  esac
done
