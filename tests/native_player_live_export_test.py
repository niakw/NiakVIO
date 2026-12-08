#!/usr/bin/env python3
"""Diagnostic-only live TV frame export contract; no real media or ADB required."""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXPORTER = ROOT / "scripts" / "export_native_player_live_frames.sh"
SUITE = ROOT / "scripts" / "run_native_corpus_tv_suite.sh"


def run_exporter(log: Path, fixture: str, output: Path, wait: int, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(EXPORTER), str(log), fixture, str(output), str(wait)],
        text=True, capture_output=True, check=False, env=env, timeout=15,
    )


def main() -> None:
    assert subprocess.run(["bash", "-n", str(EXPORTER)], check=False).returncode == 0
    assert subprocess.run(["bash", "-n", str(SUITE)], check=False).returncode == 0
    suite = SUITE.read_text(encoding="utf-8")
    assert suite.index('player-live-export.log') < suite.index(':app:connectedFullDebugAndroidTest')
    assert suite.count('FIELD_NATIVE_PLAYER_VISIBLE_ARTIFACT') == 1
    assert suite.count('export_native_player_live_frames.sh') == 2
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp)
        bin_dir = base / "bin"
        bin_dir.mkdir()
        adb = bin_dir / "adb"
        adb.write_text('''#!/usr/bin/env bash
if [[ "${FAKE_ADB_UNINSTALLED:-0}" == "1" ]]; then exit 1; fi
if [[ "$1 $2 $3" == "shell pm list" ]]; then
  echo "instrumentation:com.nuvio.tv.test/androidx.test.runner.AndroidJUnitRunner (target=com.nuvio.tv)"
elif [[ "$1 $2 $3" == "exec-out run-as com.nuvio.tv" ]]; then
  python3 -c 'import sys; sys.stdout.buffer.write(b"\\x89PNG\\r\\n\\x1a\\n"+b"0"*4096)'
else
  exit 1
fi
''', encoding="utf-8")
        adb.chmod(0o755)
        env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
        fixture = "test-work-2020"
        log = base / "log.txt"
        output = base / "frames"
        log.write_text(
            f"FIELD_NATIVE_PLAYER_LIVE_CAPTURE client=tv fixture={fixture} frames=2 "
            "during_player=true proof_authority=false\n", encoding="utf-8",
        )
        got = run_exporter(log, fixture, output, 1, env)
        assert got.returncode == 0 and "status=exported frames=2" in got.stdout, got
        assert all((output / f"official-player-live-{i}.png").stat().st_size >= 4096 for i in (0, 1))

        # Connected Gradle may uninstall the app; previously exported bytes survive.
        offline = dict(env, FAKE_ADB_UNINSTALLED="1")
        survived = run_exporter(log, fixture, output, 0, offline)
        assert survived.returncode == 0 and "status=exported frames=2" in survived.stdout, survived

        no_log = base / "no-marker.txt"
        no_log.write_text("no decoded frame event\n", encoding="utf-8")
        missing = run_exporter(no_log, "different-work", base / "not-exported", 1, env)
        assert missing.returncode == 0 and "status=marker_not_seen frames=0" in missing.stdout, missing
        assert not list((base / "not-exported").glob("*.png"))

        invalid = run_exporter(log, "../../unsafe", base / "unsafe", 0, env)
        assert invalid.returncode == 2 and "status=invalid_arguments" in invalid.stdout, invalid

        # Regression from official Purstream run 46790218034: the player emitted
        # two LIVE_CAPTURE frames, but the after-Gradle exporter lost the app.
        # Entering the player is the earlier boundary. Files appear later; the
        # instrumentation listing can point to the wrong installed variant, so
        # prefer the validated production UI launch package and only fall back
        # to instrumentation if the launch marker is absent.
        adb.write_text('''#!/usr/bin/env bash
if [[ "$1 $2 $3" == "shell pm list" ]]; then
  # Stale instrumentation targets a different Nuvio variant; the active
  # official UI launch event must win for cache ownership.
  echo "instrumentation:com.nuvio.tv.test/androidx.test.runner.AndroidJUnitRunner (target=com.nuvio.tv)"
  exit 0
fi
if [[ "$1 $2 $3" == "exec-out run-as com.nuviodebug.com" ]]; then
  cat "$FAKE_APP_CACHE/$(basename "$5")"
  exit $?
fi
exit 1
''', encoding="utf-8")
        late_cache = base / "late-cache"
        late_cache.mkdir()
        late_log = base / "player-begin.txt"
        late_log.write_text(
            "FIELD_NATIVE_UI_LAUNCHED client=tv package64=Y29tLm51dmlvZGVidWcuY29t\n"
            f"FIELD_NATIVE_PLAYER_BEGIN client=tv fixture={fixture} index=0\n",
            encoding="utf-8",
        )
        early_env = dict(env, FAKE_APP_CACHE=str(late_cache))
        live = subprocess.Popen(
            ["bash", str(EXPORTER), str(late_log), fixture, str(base / "early-frames"), "6"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=early_env,
        )
        import time
        time.sleep(1)
        for frame in (0, 1):
            (late_cache / f"niakvio-native-player-{fixture}-{frame}.png").write_bytes(
                b"\x89PNG\r\n\x1a\n" + b"2" * 4096
            )
        stdout, stderr = live.communicate(timeout=10)
        assert live.returncode == 0 and "status=exported frames=2" in stdout, (stdout, stderr)
        assert len(list((base / "early-frames").glob("official-player-live-*.png"))) == 2

        # Native Neko-Sama 48070303857: UIAutomator reported two real player
        # frames, but adb run-as could not export them. Simulate a non-debuggable
        # or run-as-denied official package; the app-scoped external fallback
        # must export only valid PNGs from the actual launched package.
        adb.write_text('''#!/usr/bin/env bash
if [[ "$1 $2 $3" == "shell pm list" ]]; then
  echo "instrumentation:com.nuvio.tv.test/androidx.test.runner.AndroidJUnitRunner (target=com.nuvio.tv)"
  exit 0
fi
if [[ "$1 $2 $3" == "exec-out run-as com.nuviodebug.com" ]]; then
  exit 13
fi
if [[ "$1 $2" == "exec-out cat" ]] &&
   [[ "$3" == /sdcard/Android/data/com.nuviodebug.com/files/niakvio-native-tests/niakvio-native-player-* ]]; then
  cat "$FAKE_EXTERNAL_CACHE/$(basename "$3")"
  exit $?
fi
exit 1
''', encoding="utf-8")
        external = base / "external"
        external.mkdir()
        for frame in (0,1):
            (external / f"niakvio-native-player-{fixture}-{frame}.png").write_bytes(
                b"\x89PNG\r\n\x1a\n" + b"X" * 4096
            )
        external_env = dict(env, FAKE_EXTERNAL_CACHE=str(external))
        from_external = run_exporter(
            late_log, fixture, base / "external-frames", 1, external_env,
        )
        assert from_external.returncode == 0 and "status=exported frames=2" in from_external.stdout, from_external
        assert len(list((base / "external-frames").glob("official-player-live-*.png"))) == 2

        # A corrupt app-scoped fallback is never an image proof.
        (external / f"niakvio-native-player-{fixture}-1.png").write_bytes(b"not-a-PNG"*1000)
        invalid_external = run_exporter(
            late_log, fixture, base / "invalid-external-frames", 1, external_env,
        )
        assert invalid_external.returncode == 0 and "frames=1" in invalid_external.stdout, invalid_external

    print("native TV live frame export contract passed: early capture, teardown survival, no marker, unsafe fixture, app-private external fallback and invalid PNG refusal")


if __name__ == "__main__":
    main()
