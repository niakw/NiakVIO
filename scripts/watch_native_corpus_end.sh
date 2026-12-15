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

# Never consume unfiltered plugin logcat, URLs, credentials or player data.
# tail --follow=name survives log creation and follows the exact suite log.
tail -n +1 --follow=name --retry -- "$LOG" | while IFS= read -r line; do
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
