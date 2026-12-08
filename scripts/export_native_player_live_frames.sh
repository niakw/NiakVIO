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

# PixelCopy's valid black SurfaceView image may compress to <4096 bytes.
# Require a structurally valid bounded PNG, not a byte-size proxy or an
# arbitrary 8-byte PNG magic. Keep the older UIAutomator contract unchanged.
valid_surface_png() {
  python3 - "$1" "${BASH_SOURCE[0]%/*}/native_tv_visual_probe.py" <<'PY'
import importlib.util
from pathlib import Path
import sys
try:
    file, parser = Path(sys.argv[1]), Path(sys.argv[2])
    if not file.is_file() or file.stat().st_size < 96 or file.stat().st_size > 32*1024*1024:
        raise ValueError('invalid_size')
    spec = importlib.util.spec_from_file_location('niakvio_native_tv_png', parser)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.inspect_png(file)
    if result['observability'] not in {'visible_scene_candidate','low_visual_information'}:
        raise ValueError('invalid_png')
except Exception:
    raise SystemExit(1)
raise SystemExit(0)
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

copy_surface_once() {
  local package="$1" frame snapshot tmp
  for frame in 0 1; do
    snapshot="$OUT_DIR/official-video-surface-${frame}.png"
    if valid_surface_png "$snapshot"; then continue; fi
    rm -f "$snapshot"
    if [[ ! "$package" =~ ^com\.nuvio[a-zA-Z0-9_.]*$ ]]; then continue; fi
    tmp="${snapshot}.tmp-${BASHPID}"
    if timeout 4s adb exec-out run-as "$package" cat "cache/niakvio-native-surface-${FIXTURE}-${frame}.png" > "$tmp" 2>/dev/null &&
       valid_surface_png "$tmp"; then
      mv -f "$tmp" "$snapshot"
    else
      rm -f "$tmp"
      if timeout 4s adb exec-out cat "/sdcard/Android/data/${package}/files/niakvio-native-tests/niakvio-native-surface-${FIXTURE}-${frame}.png" > "$tmp" 2>/dev/null &&
         valid_surface_png "$tmp"; then
        mv -f "$tmp" "$snapshot"
      else
        rm -f "$tmp"
      fi
    fi
  done
}

count_surface_valid() {
  local count=0 frame
  for frame in 0 1; do
    if valid_surface_png "$OUT_DIR/official-video-surface-${frame}.png"; then count=$((count+1)); fi
  done
  printf '%s' "$count"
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
# The second UIAutomator frame is written shortly BEFORE the second
# PixelCopy completes. Give the app-owned surface PNG a bounded opportunity
# to reach the exporter while the official APK remains installed. Never wait
# indefinitely for a missing/invalid/secure hardware surface.
if [[ "$package" =~ ^com\.nuvio[a-zA-Z0-9_.]*$ ]]; then
  for (( surface_tick=0; surface_tick<8; surface_tick++ )); do
    # The window PNG finishes immediately before the PixelCopy request.
    # Do NOT issue 8 x 2 speculative ADB reads when the official video
    # surface is absent or not yet available; wait for its typed receipt.
    if [[ -f "$LOG_FILE" ]] &&
       grep -Fq "FIELD_NATIVE_SURFACE_FRAME_CAPTURE client=tv fixture=$FIXTURE " "$LOG_FILE"; then
      copy_surface_once "$package"
    fi
    surface_frames="$(count_surface_valid)"
    if (( surface_frames==2 )); then break; fi
    if [[ -f "$LOG_FILE" ]] &&
       grep -Eq "FIELD_NATIVE_SURFACE_FRAME_CAPTURE client=tv fixture=$FIXTURE frames=0( |$)" "$LOG_FILE"; then
      break
    fi
    if (( WAIT_SECONDS==0 )); then break; fi
    sleep 0.5
  done
else
  surface_frames="$(count_surface_valid)"
fi
if (( surface_frames==2 )); then
  echo "FIELD_NATIVE_SURFACE_FRAME_EXPORT status=exported client=tv fixture=$FIXTURE frames=2 source=official_player_surface_pixelcopy proof_authority=false publication_authority=false"
else
  echo "FIELD_NATIVE_SURFACE_FRAME_EXPORT status=unavailable client=tv fixture=$FIXTURE frames=$surface_frames source=official_player_surface_pixelcopy proof_authority=false publication_authority=false"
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
