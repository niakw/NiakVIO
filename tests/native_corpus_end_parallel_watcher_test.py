#!/usr/bin/env python3
"""A real terminal ADB capture must not queue behind earlier screenshots.

Synthetic capture scripts model ADB success/failure; they never grant media
identity or playback proof. Production watcher consumes the real sanitized log.
"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WATCH = ROOT / "scripts/watch_native_corpus_end.sh"
DRAIN = ROOT / "scripts/drain_native_frontend_phase.sh"
SUITE = ROOT / "scripts/run_native_corpus_tv_suite.sh"

for script in (WATCH, DRAIN, SUITE):
    subprocess.run(["bash", "-n", str(script)], check=True)
suite = SUITE.read_text(encoding="utf-8")
assert suite.count('scripts/watch_native_corpus_end.sh') == 1
assert suite.index('scripts/watch_native_corpus_end.sh') < suite.index(':app:connectedFullDebugAndroidTest')
assert suite.count('cat "$TERMINAL_WATCH_LOG" >> "$LOG"') == 1
# A running logcat tee does not own O_APPEND. Ensure it is stopped before
# the independent receipt is appended, or the real screenshot can be lost.
assert suite.index('wait "$LOGCAT_PID"') < suite.index('cat "$TERMINAL_WATCH_LOG" >> "$LOG"')
assert suite.index('cat "$TERMINAL_WATCH_LOG" >> "$LOG"') < suite.index('FIELD_NATIVE_EVIDENCE_INSTRUMENTED client=tv')
assert suite.count('12 "$TERMINAL_WATCH_LOG"') == 1
assert 'FIELD_NATIVE_CORPUS_END client=tv fixture=$fixture ' in suite
assert 'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=corpus-end ' in suite
assert 'tail -n +1 --follow=name' not in WATCH.read_text(encoding="utf-8")

with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    backend = root / "backend.log"
    frontend = root / "frontend.log"
    terminal = root / "terminal.log"
    image_dir = root / "screens"
    fixture = "health-tv-1396-s1e1"
    capture = root / "capture.sh"
    capture.write_text(
        '#!/usr/bin/env bash\n'
        'set -euo pipefail\n'
        'mkdir -p "$3"\n'
        'printf "real-image" > "$3/real-corpus-end.png"\n'
        'echo "FIELD_NATIVE_FRONTEND_CAPTURE client=$1 phase=$2 screenshot=real-corpus-end.png bytes=10"\n',
        encoding="utf-8",
    )
    capture.chmod(0o755)
    backend.write_text(
        "FIELD_NATIVE_CORPUS_BEGIN client=tv fixture=" + fixture + " providers=1\n"
        "FIELD_NATIVE_CORPUS_END client=tv fixture=" + fixture + " errors=0\n",
        encoding="utf-8",
    )
    completed = subprocess.run(
        ["bash", str(WATCH), "tv", str(backend), fixture, str(image_dir), str(capture)],
        text=True, capture_output=True, timeout=4,
    )
    assert completed.returncode == 0, (completed.returncode, completed.stderr)
    assert completed.stdout.count("FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=corpus-end ") == 1
    assert (image_dir / "real-corpus-end.png").read_bytes() == b"real-image"
    terminal.write_text(completed.stdout, encoding="utf-8")

    # The normal watcher may be behind on earlier ADB stages. Its receipt is
    # absent, but the independent REAL screenshot must close only corpus-end.
    frontend.write_text(
        "FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=player-start screenshot=old.png bytes=10\n",
        encoding="utf-8",
    )
    drained = subprocess.run(
        ["bash", str(DRAIN), "tv", str(backend), str(frontend),
         str(os.getpid()), "1", str(terminal)],
        text=True, capture_output=True, timeout=4,
    )
    assert drained.returncode == 0, drained.stderr
    assert "status=observed" in drained.stdout
    assert "source=terminal_watcher" in drained.stdout

    # A previous fixture's CORPUS_END must never produce a receipt.
    wrong = subprocess.run(
        ["timeout", "0.5s", "bash", str(WATCH), "tv", str(backend),
         "different-fixture", str(root / "wrong"), str(capture)],
        text=True, capture_output=True, timeout=4,
    )
    assert wrong.returncode == 124, (wrong.returncode, wrong.stdout)
    assert "FIELD_NATIVE_FRONTEND_CAPTURE" not in wrong.stdout
    assert not (root / "wrong/real-corpus-end.png").exists()

    # Real backend terminal but ADB screenshot failure: no synthetic receipt.
    failed_capture = root / "failed.sh"
    failed_capture.write_text("#!/usr/bin/env bash\nexit 2\n", encoding="utf-8")
    failed_capture.chmod(0o755)
    failed = subprocess.run(
        ["bash", str(WATCH), "tv", str(backend), fixture,
         str(root / "failed"), str(failed_capture)],
        text=True, capture_output=True, timeout=4,
    )
    assert failed.returncode == 0
    assert "FIELD_NATIVE_FRONTEND_ERROR client=tv phase=corpus-end reason=terminal_capture_failed" in failed.stdout
    assert "FIELD_NATIVE_FRONTEND_CAPTURE" not in failed.stdout

    # The drain itself remains fail-closed without a real screenshot receipt.
    missing = subprocess.run(
        ["bash", str(DRAIN), "tv", str(backend), str(frontend),
         str(os.getpid()), "1", str(root / "nonexistent.log")],
        text=True, capture_output=True, timeout=4,
    )
    assert "status=missing" in missing.stdout
    assert "status=observed" not in missing.stdout

print("NATIVE_TERMINAL_WATCH_OK actual_capture_only=true replay_source_scoped=true "
      "missing_capture_fail_closed=true provider_mutation_allowed=false")
