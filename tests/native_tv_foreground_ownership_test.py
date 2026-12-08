#!/usr/bin/env python3
"""Real-classifier offline tests: no emulator, private activity output or media."""
from __future__ import annotations

import importlib.util
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/native_tv_foreground_ownership.py"
spec = importlib.util.spec_from_file_location("native_tv_foreground_ownership", SCRIPT)
assert spec is not None and spec.loader is not None
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

official = "mResumedActivity: ActivityRecord{abc u0 com.nuvio.tv/com.nuvio.tv.MainActivity t7}"
launcher = "mResumedActivity: ActivityRecord{abc u0 com.google.android.tvlauncher/.MainActivity t7}"
debug = "topResumedActivity=ActivityRecord{a u0 com.nuvio.tv.debug/com.nuvio.tv.MainActivity t7}"
assert mod.classify_dump(official) == "official_app_foreground"
assert mod.classify_dump(debug) == "official_app_foreground"
assert mod.classify_dump(launcher) == "foreign_app_foreground"
assert mod.classify_dump("mResumedActivity: ActivityRecord{a u0 other.example/.MainActivity t7}") == "foreign_app_foreground"
assert mod.classify_dump("mResumedActivity: not-parseable") == "unknown"
assert mod.classify_dump("") == "unknown"
assert mod.classify_dump(official + "\n" + launcher) == "unknown"
# Prefer the current top-resumed activity, not an earlier stale record.
assert mod.classify_dump(official + "\n" + "topResumedActivity=" + launcher) == "foreign_app_foreground"

with tempfile.TemporaryDirectory(prefix="niakvio-tv-focus-") as directory:
    binary = Path(directory) / "adb"
    raw = launcher
    binary.write_text("#!/bin/sh\nprintf '%s\\n' '" + raw + "'\n", encoding="utf-8")
    binary.chmod(0o700)
    env = dict(os.environ, PATH=directory + os.pathsep + os.environ.get("PATH", ""))
    def call(screenshot: str):
        return subprocess.run(
            ["python3", str(SCRIPT), "--screenshot", screenshot],
            capture_output=True, text=True, env=env, timeout=8,
        )
    result = call("tv-20261208T160545Z-player-result.png")
    assert result.returncode == 0, result.stderr
    assert "owner=foreign_app_foreground" in result.stdout, result.stdout
    assert "com.google" not in result.stdout
    assert "ActivityRecord" not in result.stdout
    assert "proof_authority=false publication_authority=false" in result.stdout
    assert "raw_title_retained=false" in result.stdout
    assert result.stdout.count("FIELD_NATIVE_FRONTEND_FOCUS") == 1
    assert call("../secret.png").returncode != 0
    binary.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    result = call("tv-20261208T160545Z-player-result.png")
    assert result.returncode == 0
    assert "owner=unknown" in result.stdout

# A foreground witness is not terminal HLS proof or a movie identity.
capture = (ROOT / "scripts/capture_native_device_frontend.sh").read_text()
assert '[[ "$CLIENT" == tv && "$safe_phase" == player-result ]]' in capture
assert "native_tv_foreground_ownership.py" in capture
assert "adb shell dumpsys" not in capture  # bounded in separately tested helper only
assert capture.index("adb exec-out screencap -p") < capture.index(
    "native_tv_foreground_ownership.py")
print("NATIVE_TV_FOREGROUND_OWNER_TEST_OK wrong_app_excluded=true bounded_probe=true redact=true publication=false")
