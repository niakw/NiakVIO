#!/usr/bin/env bash
# Diagnostic-only export: move a real UIAutomator screenshot out of app cache
# while the connected test is still running, before Gradle teardown/uninstall.
set -u

LOG_FILE="${1:?log required}"
FIXTURE="${2:?fixture required}"
OUT_DIR="${3:?output required}"
WAIT_SECONDS="${4:-0}"
if [[ ! "$FIXTURE" =~ ^[a-z0-9][a-z0-9-]{0,80}$ ]] ||
   [[ ! "$WAIT_SECONDS" =~ ^[0-9]{1,5}$ ]] || (( WAIT_SECONDS > 3600 )); then
  echo "FIELD_NATIVE_PLAYER_LIVE_EXPORT status=invalid_arguments frames=0 proof_authority=false"
  exit 2
fi
mkdir -p "$OUT_DIR"

valid_png() {
  python3 - "$1" <<'PY'
from pathlib import Path
import sys
p = Path(sys.argv[1])
try:
    with p.open('rb') as stream:
        signature = stream.read(8)
    valid = signature == b'\x89PNG\r\n\x1a\n' and p.stat().st_size >= 4096
except OSError:
    valid = False
raise SystemExit(0 if valid else 1)
PY
}

# Live mode: wait for the in-player log emitted *after* takeScreenshot. A
# synchronous post-gradle export can lose the app cache on test teardown.
if (( WAIT_SECONDS > 0 )); then
  found=0
  for (( tick=0; tick<WAIT_SECONDS; tick++ )); do
    if [[ -f "$LOG_FILE" ]] && grep -Fq "FIELD_NATIVE_PLAYER_LIVE_CAPTURE client=tv fixture=$FIXTURE frames=" "$LOG_FILE"; then
      found=1
      break
    fi
    sleep 1
  done
  if (( found == 0 )); then
    echo "FIELD_NATIVE_PLAYER_LIVE_EXPORT status=marker_not_seen frames=0 proof_authority=false"
    exit 0
  fi
fi

package="$(adb shell pm list instrumentation 2>/dev/null |
  tr -d '\r' |
  sed -nE 's/^instrumentation:[^[:space:]]+[[:space:]]+[(]target=([a-zA-Z][a-zA-Z0-9_.]{2,120})[)].*/\1/p' |
  grep -E '^com[.]nuvio([.]|$)|^com[.]nuviodebug([.]|$)' | head -n 1)"
# If Gradle removed the test instrumentation, already-exported frames still
# count. Never derive a privileged package from an untrusted provider URL.
frames=0
for frame in 0 1; do
  snapshot="$OUT_DIR/official-player-live-${frame}.png"
  if valid_png "$snapshot"; then
    frames=$((frames+1))
    continue
  fi
  rm -f "$snapshot"
  if [[ ! "$package" =~ ^com\.nuvio[a-zA-Z0-9_.]*$ ]]; then
    continue
  fi
  for attempt in 1 2 3; do
    temp="${snapshot}.tmp-${BASHPID}"
    if timeout 8s adb exec-out run-as "$package" cat "cache/niakvio-native-player-${FIXTURE}-${frame}.png" > "$temp" 2>/dev/null &&
       valid_png "$temp"; then
      mv -f "$temp" "$snapshot"
      frames=$((frames+1))
      break
    fi
    rm -f "$temp"
    sleep 0.2
  done
done
if (( frames == 2 )); then
  status=exported
elif [[ ! "$package" =~ ^com\.nuvio[a-zA-Z0-9_.]*$ ]]; then
  status=target_package_unavailable
else
  status=copy_or_png_invalid
fi
echo "FIELD_NATIVE_PLAYER_LIVE_EXPORT status=$status frames=$frames source=inside_production_player proof_authority=false"
