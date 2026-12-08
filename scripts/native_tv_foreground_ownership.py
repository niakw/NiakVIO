#!/usr/bin/env python3
"""Redacted post-frame owner of the actual official Android TV foreground.

This is *not* a decoder, media identity or screenshot-ownership certificate:
dumpsys is sampled just after screencap and the activity may change meanwhile.
It only helps reject known foreign-app snapshots from visual diagnosis.
No raw activity/package strings, dumpsys output or screenshot pixels are logged.
"""
from __future__ import annotations

import argparse
import re
import subprocess

SCREEN = re.compile(r"tv-[0-9]{8}T[0-9]{6}Z-player-result\.png\Z")
OWNED_TV = re.compile(r"com\.nuvio\.tv(?:\.[a-z0-9_]+)?\Z", re.I)
PACKAGE = re.compile(r"\b([a-z][a-z0-9_]*(?:\.[a-z0-9_]+){1,20})/[a-zA-Z0-9_.$]+")
MAX_DUMP_BYTES = 2 * 1024 * 1024


def classify_dump(raw: str) -> str:
    top, resumed = set(), set()
    for line in raw.splitlines()[:12000]:
        if "topResumedActivity" in line:
            group = top
        elif "mResumedActivity" in line:
            group = resumed
        else:
            continue
        found = PACKAGE.findall(line)
        if len(found) == 1:
            group.add(found[0].lower())
        elif len(found) > 1:
            return "unknown"
    owners = top if top else resumed
    if len(owners) != 1:
        return "unknown"
    owner = next(iter(owners))
    return "official_app_foreground" if OWNED_TV.fullmatch(owner) else "foreign_app_foreground"


def observe() -> str:
    try:
        completed = subprocess.run(
            ["adb", "shell", "dumpsys", "activity", "activities"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=2.5, check=False,
        )
        if completed.returncode != 0 or len(completed.stdout) > MAX_DUMP_BYTES:
            return "unknown"
        return classify_dump(completed.stdout.decode("utf-8", errors="replace"))
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return "unknown"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshot", required=True)
    args = parser.parse_args()
    if not SCREEN.fullmatch(args.screenshot):
        parser.error("invalid screenshot identifier")
    owner = observe()
    print(
        f"FIELD_NATIVE_FRONTEND_FOCUS client=tv phase=player-result "
        f"screenshot={args.screenshot} owner={owner} "
        "observer=bounded_adb_dumpsys proof_authority=false "
        "publication_authority=false raw_title_retained=false"
    )


if __name__ == "__main__":
    main()
