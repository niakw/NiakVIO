#!/usr/bin/env python3
"""Native frontend screenshot phase must be attached to the actual player result.

The old wildcard FIELD_NATIVE_PLAYER* fired on _ENTRY before the player was
ready. It produced a misleading "player-result" image of the login/splash UI
even though the final reader event was emitted much later. A ready-state
screenshot is only evidence when captured *after* the exact terminal marker.
"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WATCHER = ROOT / "scripts/watch_native_device_frontend.sh"
code = WATCHER.read_text(encoding="utf-8")
assert '*"FIELD_NATIVE_PLAYER "*) capture_once "player-result"' in code
assert "*FIELD_NATIVE_PLAYER*) capture_once" not in code


def observed(events: list[str]) -> list[str]:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        bin_dir = root / "bin"
        bin_dir.mkdir()
        adb = bin_dir / "adb"
        adb.write_text(
            '#!/usr/bin/env bash\n'
            'set -euo pipefail\n'
            'test "$1" = "logcat"\n'
            'printf "%s\\n" "$NIAKVIO_FAKE_LOGCAT"\n',
            encoding="utf-8",
        )
        adb.chmod(0o755)
        capture = root / "capture.sh"
        capture.write_text(
            '#!/usr/bin/env bash\n'
            'set -euo pipefail\n'
            'printf "%s\\n" "$2" >> "$3/observed.txt"\n',
            encoding="utf-8",
        )
        capture.chmod(0o755)
        env = os.environ.copy()
        env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
        env["NIAKVIO_FAKE_LOGCAT"] = "\n".join(events)
        result = subprocess.run(
            ["bash", str(WATCHER), "tv", str(root), str(capture)],
            env=env, capture_output=True, text=True, timeout=8,
        )
        assert result.returncode == 0, (result.stdout, result.stderr)
        out = root / "observed.txt"
        return out.read_text(encoding="utf-8").splitlines() if out.exists() else []


onboarding = (
    "I/NiakvioCorpus: FIELD_NATIVE_TV_ONBOARDING client=tv "
    "state=home_observed guest_prompt=true guest_selected=true "
    "home_visible=true auth_still_visible=false test_only=true"
)
assert observed([onboarding]) == ["onboarding"], "TV guest UI must be captured on genuine marker"
assert observed([onboarding, onboarding]) == ["onboarding"], "no duplicated auth screenshots"
assert observed([
    "I/NiakvioCorpus: FIELD_NATIVE_TV_ONBOARDING client=mobile state=home_observed"
]) == [], "mobile marker cannot claim TV onboarding"
assert observed([
    "I/NiakvioCorpus: FIELD_NATIVE_TV_ONBOARDING_CLIENT client=tv state=home_observed"
]) == [], "partial diagnostic token cannot claim TV onboarding"

entry = "I/NiakvioCorpus: FIELD_NATIVE_PLAYER_ENTRY client=tv index=0 entry=nuvio-production-player"
begin = "I/NiakvioCorpus: FIELD_NATIVE_PLAYER_BEGIN client=tv index=0"
actual = "I/NiakvioCorpus: FIELD_NATIVE_PLAYER client=tv index=0 state=ready engine=nuvio-tv-production"
fail = "I/NiakvioCorpus: FIELD_NATIVE_PLAYER client=tv index=0 state=error engine=nuvio-tv-production"
assert observed([entry]) == [], "player entry is not a terminal screenshot"
assert observed([begin]) == ["player-start"], "begin is not a result"
assert observed([actual]) == ["player-result"], "only a terminal field permits result"
assert observed([entry, begin, actual]) == ["player-start", "player-result"]
visible = "I/NiakvioCorpus: FIELD_NATIVE_PLAYER_VISUAL_READY client=tv video_width=864 video_height=488 proof_authority=false"
assert observed([visible]) == ["player-visible"]
assert observed([entry, begin, visible, actual]) == ["player-start", "player-visible", "player-result"]
assert observed([entry, fail]) == ["player-result"], "failed player still needs a terminal screenshot"
assert observed([entry, begin, entry, begin, actual, actual]) == [
    "player-start", "player-result"
], "one screenshot per actual phase"
print("Native frontend watcher exact PLAYER vs ENTRY/BEGIN screenshot timing contract passed")


# Real 14 Dec Purstream Android TV #49397488870 emitted CORPUS_END while its
# player-result screenshot was still being processed. The old script killed
# the watcher with that terminal capture unconsumed. A bounded drain may only
# accept a real capture receipt, not manufacture media_verified or UI tracks.
DRAIN = ROOT / "scripts/drain_native_frontend_phase.sh"
for suite_path in (
    ROOT / "scripts/run_native_corpus_tv_suite.sh",
    ROOT / "scripts/run_native_catalog_fallback_tv.sh",
    ROOT / "scripts/run_native_corpus_mobile_suite.sh",
    ROOT / "scripts/run_native_catalog_fallback_mobile.sh",
):
    source = suite_path.read_text(encoding="utf-8")
    client = "mobile" if "mobile" in suite_path.name else "tv"
    expected = f'bash "$NIAKVIO/scripts/drain_native_frontend_phase.sh" {client} "$LOG" "$FRONT_LOG" "$WATCH_PID" 12'
    assert source.count(expected) == 1, (suite_path, "no terminal frontend drain")
    assert source.index(expected) < source.index('kill "$WATCH_PID"'), suite_path

assert "proof_authority=false" in DRAIN.read_text(encoding="utf-8")
assert "FIELD_NATIVE_FRONTEND_CAPTURE client=$CLIENT phase=corpus-end screenshot=" in DRAIN.read_text(encoding="utf-8")

def check_drain(front_value: str, *, backend_end: bool = True, delayed: bool = False) -> str:
    import threading
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        backend, frontend = root / "backend.log", root / "frontend.log"
        backend.write_text(
            "I/NiakvioCorpus: FIELD_NATIVE_CORPUS_END client=tv fixture=health-tv-1396-s1e1 errors=0\n"
            if backend_end else "FIELD_NATIVE_CORPUS_BEGIN client=tv fixture=health-tv-1396-s1e1\n",
            encoding="utf-8",
        )
        frontend.write_text("" if delayed else front_value, encoding="utf-8")
        timer = None
        if delayed:
            timer = threading.Timer(0.2, lambda: frontend.write_text(front_value, encoding="utf-8"))
            timer.start()
        result = subprocess.run(
            ["bash", str(DRAIN), "tv", str(backend), str(frontend), str(os.getpid()), "1"],
            capture_output=True, text=True, timeout=5,
        )
        if timer is not None:
            timer.join(timeout=3)
        assert result.returncode == 0, (result.stdout, result.stderr)
        return result.stdout.strip()


real_end = "FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=corpus-end screenshot=tv-20261214T214835Z-corpus-end.png bytes=10610\n"
assert "status=observed" in check_drain(real_end)
assert "status=observed" in check_drain(real_end, delayed=True)
assert "status=no_backend_terminal" in check_drain(real_end, backend_end=False)
assert "status=missing" in check_drain(
    "FIELD_NATIVE_FRONTEND_CAPTURE client=mobile phase=corpus-end screenshot=mobile-20261214T214835Z-corpus-end.png bytes=10610\n"
), "an unrelated client's screenshot cannot close the TV phase"
bad = subprocess.run(
    ["bash", str(DRAIN), "tv", "/missing", "/missing", "0", "1"],
    capture_output=True, text=True, timeout=3,
)
assert bad.returncode != 0, "invalid watcher process must not be trusted"
print("Native frontend terminal drain: real receipt required, bounded, multi-client safe")


# Exact, immutable, redacted corpus stream replaces a lossy second logcat
# subscriber; the screenshot phase must be observed, never synthesized.
for path in (
    ROOT / "scripts/run_native_corpus_tv_suite.sh",
    ROOT / "scripts/run_native_catalog_fallback_tv.sh",
    ROOT / "scripts/run_native_corpus_mobile_suite.sh",
    ROOT / "scripts/run_native_catalog_fallback_mobile.sh",
):
    c = "mobile" if "mobile" in path.name else "tv"
    expected = f'bash "$FRONTEND_WATCHER" {c} "$FRONT_DIR" "$FRONTEND_CAPTURE" "$LOG"'
    assert path.read_text(encoding="utf-8").count(expected) == 1
watcher_source = WATCHER.read_text(encoding="utf-8")
assert 'exec 3< "$BACKEND_LOG"' in watcher_source
assert 'if IFS= read -r line <&3; then' in watcher_source
assert 'SOURCE=(tail -n +1 --follow=name' not in watcher_source

with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    backend = root / "backend.log"
    backend.write_text("\n".join([
        "I/NiakvioCorpus: FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=health-tv-1396-s1e1",
        "I/NiakvioCorpus: FIELD_NATIVE_PLAYER_ENTRY client=tv",
        "I/NiakvioCorpus: FIELD_NATIVE_PLAYER_BEGIN client=tv",
        "I/NiakvioCorpus: FIELD_NATIVE_PLAYER client=tv state=ready",
        "I/NiakvioCorpus: FIELD_NATIVE_CORPUS_END client=tv fixture=health-tv-1396-s1e1",
    ]) + "\n", encoding="utf-8")
    capture = root / "capture.sh"
    capture.write_text('#!/usr/bin/env bash\nprintf "%s\\n" "$2" >> "$3/observed.txt"\n', encoding="utf-8")
    capture.chmod(0o755)
    result = subprocess.run(
        ["timeout", "--signal=TERM", "--kill-after=1s", "2s", "bash",
         str(WATCHER), "tv", str(root), str(capture), str(backend)],
        capture_output=True, text=True, timeout=5,
    )
    assert result.returncode in (0, 124), (result.stdout, result.stderr)
    phases = (root / "observed.txt").read_text(encoding="utf-8").splitlines()
    assert phases == ["provider-loading", "player-start", "player-result", "corpus-end"], phases
print("Native frontend single-source logcat: exact source end + actual screenshot receipt")
