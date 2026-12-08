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

find_target_package() {
  local package
  # The official UI launch event identifies the *running* production app.
  # An AVD can retain instrumentation entries for another Nuvio variant;
  # selecting the first pm entry could read the wrong app's cache.
  if [[ -f "$LOG_FILE" ]]; then
    package="$(python3 - "$LOG_FILE" <<'PY'
import base64,re,sys
try:
    with open(sys.argv[1],encoding='utf-8',errors='replace') as stream:
        raw=stream.read(2*1024*1024)
    matches=re.findall(r'FIELD_NATIVE_UI_LAUNCHED client=tv package64=([A-Za-z0-9+/=]{8,180})',raw)
    if matches:
        package=base64.b64decode(matches[-1],validate=True).decode('ascii')
        if re.fullmatch(r'com\.nuvio[a-zA-Z0-9_.]{0,100}',package):
            print(package,end='')
except (OSError,ValueError,UnicodeDecodeError):
    pass
PY
)"
    if [[ "$package" =~ ^com\.nuvio[a-zA-Z0-9_.]*$ ]]; then
      printf '%s' "$package"
      return
    fi
  fi
  # Older official runs may lack UI launch evidence. Use the bounded
  # instrumentation target only as a fallback; never guess a package.
  package="$(adb shell pm list instrumentation 2>/dev/null |
    tr -d '\r' |
    sed -nE 's/^instrumentation:[^[:space:]]+[[:space:]]+[(]target=([a-zA-Z][a-zA-Z0-9_.]{2,120})[)].*/\1/p' |
    grep -E '^com[.]nuvio([.]|$)|^com[.]nuviodebug([.]|$)' | head -n 1)"
  if [[ "$package" =~ ^com\.nuvio[a-zA-Z0-9_.]*$ ]]; then
    printf '%s' "$package"
  fi
}

copy_once() {
  local package="$1" frame snapshot tmp
  for frame in 0 1; do
    snapshot="$OUT_DIR/official-player-live-${frame}.png"
    if valid_png "$snapshot"; then continue; fi
    rm -f "$snapshot"
    if [[ ! "$package" =~ ^com\.nuvio[a-zA-Z0-9_.]*$ ]]; then continue; fi
    tmp="${snapshot}.tmp-${BASHPID}"
    if timeout 4s adb exec-out run-as "$package" cat "cache/niakvio-native-player-${FIXTURE}-${frame}.png" > "$tmp" 2>/dev/null &&
       valid_png "$tmp"; then
      mv -f "$tmp" "$snapshot"
    else
      rm -f "$tmp"
      # Android's official package may not grant run-as. A second copy was
      # written to the same app's private external test directory. This is
      # NOT a public gallery path; retain package/fixture validation and
      # accept only actual PNG bytes before exposing a diagnostic witness.
      if timeout 4s adb exec-out cat "/sdcard/Android/data/${package}/files/niakvio-native-tests/niakvio-native-player-${FIXTURE}-${frame}.png" > "$tmp" 2>/dev/null &&
         valid_png "$tmp"; then
        mv -f "$tmp" "$snapshot"
      else
        rm -f "$tmp"
      fi
    fi
  done
}

count_valid() {
  local frames=0 frame
  for frame in 0 1; do
    if valid_png "$OUT_DIR/official-player-live-${frame}.png"; then frames=$((frames+1)); fi
  done
  printf '%s' "$frames"
}

package=""
seen=0
frames="$(count_valid)"
if (( WAIT_SECONDS > 0 )); then
  # LIVE_CAPTURE occurs only after the screenshots are taken. Starting ADB
  # there loses the app cache during Gradle teardown. Begin while the
  # official player is entering, poll for each PNG, then export immediately.
  for (( tick=0; tick<WAIT_SECONDS*2 && frames<2; tick++ )); do
    if [[ -f "$LOG_FILE" ]] && (
      grep -Fq "FIELD_NATIVE_PLAYER_BEGIN client=tv fixture=$FIXTURE " "$LOG_FILE" ||
      grep -Fq "FIELD_NATIVE_PLAYER_LIVE_CAPTURE client=tv fixture=$FIXTURE " "$LOG_FILE"
    ); then
      seen=1
    fi
    if (( seen )); then
      if [[ ! "$package" =~ ^com\.nuvio[a-zA-Z0-9_.]*$ ]]; then
        package="$(find_target_package)"
      fi
      copy_once "$package"
      frames="$(count_valid)"
    fi
    if (( frames<2 )); then sleep 0.5; fi
  done
else
  package="$(find_target_package)"
  copy_once "$package"
  frames="$(count_valid)"
fi
if (( frames==2 )); then
  status=exported
elif (( WAIT_SECONDS>0 && seen==0 )); then
  status=marker_not_seen
elif [[ ! "$package" =~ ^com\.nuvio[a-zA-Z0-9_.]*$ ]]; then
  status=target_package_unavailable
else
  status=copy_or_png_invalid
fi
echo "FIELD_NATIVE_PLAYER_LIVE_EXPORT status=$status frames=$frames source=inside_production_player proof_authority=false"
