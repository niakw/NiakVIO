#!/usr/bin/env python3
"""Classify exact FORCE candidate paths outside the workflow YAML.

Tracked changes stay fail-closed. A tiny allowlist suppresses only known
untracked build products created by the current CI job.
"""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
SHA40 = re.compile(r"^[0-9a-f]{40}$")
ALLOWED_EXACT = {
    "provider-overrides.json", "provider-hubs.json", "provider_catalog.json",
    "sources.json", "manifest.json", "PROVENANCE.json",
    "provider-v3-materialization.json", "FILE-HASHES.json",
    "PATCH-SHA256SUMS.txt", "SHA256SUMS.json",
    "automation/provider-v3-static-knowledge.json",
    "automation/provider-v3-recognition-seeds.json",
}
ALLOWED_PREFIXES = (
    "providers/", "provider-bases/", "provider-disabled/", "provider-old/",
    "vf/", "no-anime/", "vf-no-anime/", "scripts/provider_patches/",
)
EVIDENCE_EXACT = {
    "PROVIDER_CENSUS_STATUS.md", "provider-v3-quick-yield.json",
    "availability-history.json", "availability-report.json",
    # Route-proof manifest policy writes this tracked diagnostic report.
    # It is evidence, not a provider publication input.
    "health-report.json",
}
EVIDENCE_PREFIXES = ("automation/",)
IGNORED_UNTRACKED_EXACT = {".brain-llm-static/", "health-report.json"}
IGNORED_UNTRACKED_PREFIXES = (
    ".brain-llm-static/",
    "tools/waf-okhttp-probe/target/",
)


def normalize(values: Iterable[str]) -> set[str]:
    return {str(value).strip() for value in values if str(value).strip()}


def classify_candidate_paths(
    tracked: Iterable[str],
    untracked: Iterable[str],
) -> tuple[list[str], list[str]]:
    tracked_set = normalize(tracked)
    untracked_set = {
        path for path in normalize(untracked)
        if path not in IGNORED_UNTRACKED_EXACT
        and not path.startswith(IGNORED_UNTRACKED_PREFIXES)
    }
    candidate: list[str] = []
    unexpected: list[str] = []
    evidence: list[str] = []
    for path in sorted(tracked_set | untracked_set):
        if path in ALLOWED_EXACT or path.startswith(ALLOWED_PREFIXES):
            candidate.append(path)
        elif path in EVIDENCE_EXACT or path.startswith(EVIDENCE_PREFIXES):
            evidence.append(path)
        else:
            unexpected.append(path)
    if unexpected:
        raise ValueError(
            "Force Repair candidate crossed direct-apply boundary: "
            + ",".join(unexpected)
        )
    return candidate, evidence


def git_lines(*args: str) -> list[str]:
    return subprocess.check_output(
        ["git", *args],
        cwd=ROOT,
        text=True,
    ).splitlines()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-sha", required=True)
    args = parser.parse_args()
    base = args.base_sha.strip().casefold()
    if not SHA40.fullmatch(base):
        raise SystemExit("exact 40-hex base SHA required")
    tracked = git_lines("diff", "--name-only", base)
    untracked = git_lines("ls-files", "--others", "--exclude-standard")
    try:
        candidate, _evidence = classify_candidate_paths(tracked, untracked)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    for path in candidate:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
