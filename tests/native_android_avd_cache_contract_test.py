#!/usr/bin/env python3
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
ANDROID = (ROOT / ".github/workflows/native-mobile-android-reader.yml").read_text(encoding="utf-8")
TV = ANDROID
IOS = (ROOT / ".github/workflows/native-mobile-ios-reader.yml").read_text(encoding="utf-8")
prime = (ROOT / "scripts/prime_android_lab_adb.sh").read_text(encoding="utf-8")
prebuild = (ROOT / "scripts/prebuild_native_android_reader_suite.sh").read_text(encoding="utf-8")
tv_suite = (ROOT / "scripts/run_native_corpus_tv_suite.sh").read_text(encoding="utf-8")
mobile_suite = (ROOT / "scripts/run_native_corpus_mobile_suite.sh").read_text(encoding="utf-8")
ios_suite = (ROOT / "scripts/run_native_corpus_ios_suite.sh").read_text(encoding="utf-8")
watcher = (ROOT / "scripts/watch_native_device_frontend.sh").read_text(encoding="utf-8")

assert "avd-v6-${{ runner.os }}-tv-api31-android-tv-x86-tv_1080p" in TV
assert "avd-v6-${{ runner.os }}-mobile-api35-google_apis-x86_64-pixel_2" in ANDROID
for workflow in (TV, ANDROID):
    for line in workflow.splitlines():
        if "key: avd-v6-" in line:
            assert "needs.resolve.outputs" not in line
    assert "~/.android/adb*" in workflow
    assert "~/.android/debug.keystore" in workflow
    assert "-no-snapshot-load -no-window -gpu swiftshader_indirect -noaudio -no-boot-anim" in workflow
    assert "-no-snapshot-save -no-window -gpu swiftshader_indirect -noaudio -no-boot-anim" in workflow
    assert "force-avd-creation: false" in workflow
    assert "bash niakvio/scripts/prime_android_lab_adb.sh" in workflow
    assert "prebuild_native_android_reader_suite.sh" in workflow
    assert "NIAKVIO_SKIP_ANDROID_PREBUILD: \"1\"" in workflow

assert "projection: global" in TV
assert "projection: vf" in TV
assert "manifest: manifest.json" in TV
assert "manifest: vf/manifest.json" in TV
assert "NIAKVIO_TARGET_MANIFEST: ${{ matrix.manifest }}" in TV
# Projection matrices must not fragment the expensive Android AVD caches.
for line in TV.splitlines():
    if "key: avd-v6-" in line:
        assert "matrix.projection" not in line
        assert "matrix.manifest" not in line
assert "Execute rotating movie TV anime in one TV boot" in TV
assert "Execute rotating movie TV anime in one Mobile Android boot" in ANDROID

for suite in (tv_suite, mobile_suite):
    # Reader/playback outcomes are observational evidence. The suite may fail
    # only on the production smoke gate or declared-provider/app-selection gates,
    # not on a retired global reader-success switch.
    assert 'reader_outcome=observational' in suite
    assert 'blocking=false' in suite
    assert 'FINAL_STATUS=$SMOKE_STATUS' in suite
    assert "NIAKVIO_NATIVE_PLAYER_OUTCOME_GLOBAL_GATE" not in suite
    assert "REQUIRE_READER_SUCCESS" not in suite
    # Android Lab evidence must be visible while the single persistent AVD is
    # still executing, not dumped only after Gradle returns.
    assert 'live_logcat=true' in suite
    # Android logging must use owned direct-file background writers, not the
    # retired process-substitution tee that kept emulator-runner stdout open.
    # O_APPEND preserves late frontend receipts in the same log.
    assert re.search(r'(?m)^\s*adb logcat -v brief .* >> "\$LOG" 2>&1 &$', suite)
    assert re.search(r'(?m)^\s*bash "\$FRONTEND_WATCHER" (?:tv|mobile) .* > "\$FRONT_LOG" 2>&1 &$', suite)
    assert 'LOGCAT_PID=$!' in suite and 'WATCH_PID=$!' in suite
    assert 'kill "$LOGCAT_PID"' in suite and 'wait "$LOGCAT_PID"' in suite
    assert 'kill "$WATCH_PID"' in suite and 'wait "$WATCH_PID"' in suite
    assert 'cat "$FRONT_LOG" >> "$LOG"' in suite
    assert '> >(tee' not in suite
    if 'adb logcat -d' in suite:
        # Live logcat remains the canonical stream; a single bounded
        # post-fixture dump is permitted only for transient PluginRuntime
        # console frames that use dynamic Android tags not in the live filter.
        # Never persist/echo its raw output: it must pass directly to the
        # privacy-safe enum-only sanitizer before reaching the evidence log.
        assert suite is tv_suite
        assert suite.count('adb logcat -d') == 1
        assert 'timeout --signal=TERM --kill-after=3s 15s adb logcat -d -v brief' in suite
        assert '| python3 -u "${NIAKVIO}/scripts/sanitize_native_plugin_console.py"' in suite
        assert '--client tv --provider "$TARGET_PROVIDER" --fixture "$fixture" >> "$LOG"' in suite
        assert 'raw_content_logged=false' in suite

# One-fixture fallback uses precisely the same owned writer lifecycle.
for suffix in ("tv", "mobile"):
    fallback = (ROOT / f"scripts/run_native_catalog_fallback_{suffix}.sh").read_text(
        encoding="utf-8"
    )
    assert re.search(r'(?m)^adb logcat -v brief .* >> "\$LOG" 2>&1 &$', fallback)
    assert re.search(r'(?m)^bash "\$FRONTEND_WATCHER" (?:tv|mobile) .* > "\$FRONT_LOG" 2>&1 &$', fallback)
    assert 'LOGCAT_PID=$!' in fallback and 'WATCH_PID=$!' in fallback
    assert 'kill "$LOGCAT_PID"' in fallback and 'wait "$LOGCAT_PID"' in fallback
    assert 'kill "$WATCH_PID"' in fallback and 'wait "$WATCH_PID"' in fallback
    assert 'cat "$FRONT_LOG" >> "$LOG"' in fallback
    assert '> >(tee' not in fallback
# Watcher reads the selected log through an owned shell descriptor; no
# detached tail follower may inherit runner stdout after Gradle completes.
assert 'exec 3< "$BACKEND_LOG"' in watcher
assert 'tail --follow' not in watcher

# Demonstrate the data-loss mechanism, not only a string assertion: an old
# file-offset writer destroys a late receipt, while append-mode always keeps it.
import tempfile
with tempfile.TemporaryDirectory() as td:
    path = Path(td) / "sanitized.log"
    path.write_text("", encoding="utf-8")
    with path.open("ab", buffering=0) as writer:
        writer.write(b"FIELD_NATIVE_CORPUS_BEGIN\n")
        with path.open("ab", buffering=0) as receipt:
            receipt.write(b"FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=corpus-end screenshot=real.png\n")
        writer.write(b"FIELD_NATIVE_CORPUS_END\n")
    output = path.read_text(encoding="utf-8")
    assert output.count("FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=corpus-end ") == 1
    assert output.index("FIELD_NATIVE_CORPUS_BEGIN") < output.index("FIELD_NATIVE_FRONTEND_CAPTURE")
    assert output.index("FIELD_NATIVE_FRONTEND_CAPTURE") < output.index("FIELD_NATIVE_CORPUS_END")

# TV owns its PluginManager path and therefore has only the declared-provider
# matrix beyond the production smoke gate. Mobile additionally proves the real
# app discovery path through getEnabledScrapersForType().
assert 'if [[ "$MATRIX_STATUS" -ne 0 ]]; then FINAL_STATUS=2; fi' in tv_suite
assert 'APP_SELECTION_GATE=' not in tv_suite
assert 'APP_SELECTION_STATUS=0' in mobile_suite
assert 'python3 "$APP_SELECTION_GATE" --client mobile "${LOGS[@]}"' in mobile_suite
assert 'if [[ "$MATRIX_STATUS" -ne 0 || "$APP_SELECTION_STATUS" -ne 0 ]]; then FINAL_STATUS=2; fi' in mobile_suite
assert "app_selection_status=$APP_SELECTION_STATUS" in mobile_suite

assert "NIAKVIO_NATIVE_PLAYER_OUTCOME_GLOBAL_GATE: \"1\"" not in TV
assert "NIAKVIO_NATIVE_PLAYER_OUTCOME_GLOBAL_GATE: \"1\"" not in ANDROID

assert "sdkmanager" in prime
assert "--install platform-tools" in prime
assert "adb start-server" in prime
assert prebuild.count("--max-workers=1") >= 2

assert "runs-on: xcode-27" in IOS
assert "iphonesimulator" in ios_suite
assert 'xcrun simctl launch --terminate-running-process --console "$UDID" "$BUNDLE_ID" > >(tee -a "$LOG") 2>&1 &' in ios_suite
assert '\ncat "$LOG"\n' not in ios_suite
assert "NuvioPlayerBridgeFactory" in (ROOT / "scripts/prepare_native_ios_reader_acceptance.py").read_text(encoding="utf-8")
assert "PluginRepository.executeScraper" in (ROOT / "scripts/prepare_native_ios_reader_acceptance.py").read_text(encoding="utf-8")

print("native platform persistence contract passed: android_tv_mobile_one_workflow=true tv_single_boot=true android_single_boot=true ios_simulator=true live_logs=true log_writer_fd_owned=true app_selection_gate=true")
