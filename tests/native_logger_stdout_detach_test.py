#!/usr/bin/env python3
"""Regression for a completed official-TV test hanging 3h in emulator-runner.

In #49435518896 and #49447486947 Gradle finished and produced native evidence,
but an orphan process-substitution tee/tail retained the action output stream.
Exercise the exact Bash logger commands under a captured stdout pipe. They must
preserve sanitized structured evidence and release the stream after owned waits.
"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SUITES = (
    "scripts/run_native_corpus_tv_suite.sh",
    "scripts/run_native_catalog_fallback_tv.sh",
    "scripts/run_native_corpus_mobile_suite.sh",
    "scripts/run_native_catalog_fallback_mobile.sh",
)

for relative in SUITES:
    source = (ROOT / relative).read_text(encoding="utf-8")
    client = "mobile" if "mobile" in relative else "tv"
    logcat = [
        line.strip() for line in source.splitlines()
        if line.strip().startswith("adb logcat -v brief ")
        and ' "$LOG" 2>&1 &' in line
    ]
    watcher = [
        line.strip() for line in source.splitlines()
        if line.strip().startswith('bash "$FRONTEND_WATCHER" ' + client + " ")
        and ' "$FRONT_LOG" 2>&1 &' in line
    ]
    assert len(logcat) == 1 and len(watcher) == 1, (relative, logcat, watcher)
    assert logcat[0].endswith('>> "$LOG" 2>&1 &'), relative
    assert watcher[0].endswith('> "$FRONT_LOG" 2>&1 &'), relative
    assert '> >(' not in logcat[0] + watcher[0], relative
    assert source.index('wait "$LOGCAT_PID"') < source.index(
        'FIELD_NATIVE_EVIDENCE_INSTRUMENTED client=' + client
    ), relative

    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        bin_dir = base / "bin"
        bin_dir.mkdir()
        fake_adb = bin_dir / "adb"
        fake_adb.write_text(
            "#!/usr/bin/env bash\n"
            "set -eu\n"
            "test \"$1\" = logcat\n"
            'printf "FIELD_NATIVE_CORPUS_END client=%s fixture=fixture errors=0\\n" "$FAKE_CLIENT"\n'
            "trap 'exit 0' TERM\n"
            "while :; do sleep 0.05; done\n",
            encoding="utf-8",
        )
        fake_adb.chmod(0o755)
        fake_watcher = base / "watcher.sh"
        fake_watcher.write_text(
            "#!/usr/bin/env bash\n"
            "set -eu\n"
            'printf "FIELD_NATIVE_FRONTEND_CAPTURE client=%s phase=corpus-end screenshot=real.png bytes=12\\n" "$1"\n'
            "trap 'exit 0' TERM\n"
            "while :; do sleep 0.05; done\n",
            encoding="utf-8",
        )
        script = "\n".join([
            "set -euo pipefail",
            'LOG="$TEST_ROOT/backend.log"',
            'FRONT_LOG="$TEST_ROOT/frontend.log"',
            'FRONT_DIR="$TEST_ROOT"',
            'FRONTEND_CAPTURE="$TEST_ROOT/unneeded"',
            'FRONTEND_WATCHER="$TEST_ROOT/watcher.sh"',
            logcat[0],
            "LOGCAT_PID=$!",
            watcher[0],
            "WATCH_PID=$!",
            "sleep 0.2",
            'kill "$WATCH_PID" "$LOGCAT_PID" 2>/dev/null || true',
            'wait "$WATCH_PID" 2>/dev/null || true',
            'wait "$LOGCAT_PID" 2>/dev/null || true',
            'test -s "$LOG"',
            'test -s "$FRONT_LOG"',
            'printf "SHELL_STDOUT_RELEASED\\n"',
        ]) + "\n"
        env = os.environ.copy()
        env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
        env["TEST_ROOT"] = str(base)
        env["FAKE_CLIENT"] = client
        # A stray tee/tail inheriting this stdout pipe would keep
        # subprocess.run(capture_output=True) waiting after the shell exited.
        proc = subprocess.run(
            ["bash", "-c", script], env=env, capture_output=True,
            text=True, timeout=4,
        )
        assert proc.returncode == 0, (relative, proc.stdout, proc.stderr)
        assert proc.stdout.strip() == "SHELL_STDOUT_RELEASED", (relative, proc.stdout)
        backend = (base / "backend.log").read_text(encoding="utf-8")
        frontend = (base / "frontend.log").read_text(encoding="utf-8")
        assert "FIELD_NATIVE_CORPUS_END client=" + client in backend, relative
        assert "FIELD_NATIVE_FRONTEND_CAPTURE client=" + client in frontend, relative
        assert "FIELD_NATIVE_CORPUS_END" not in proc.stdout, relative

print("NATIVE_LOGGER_STDOUT_DETACH_OK suites=4 real_log_receipts=true "
      "subprocess_stdout_closed=true process_substitution_removed=true "
      "media_authority=false")
