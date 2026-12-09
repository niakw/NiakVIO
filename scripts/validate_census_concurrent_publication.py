#!/usr/bin/env python3
"""Allow only source-authority-identical display commits above a tested census SHA."""
from __future__ import annotations
import argparse
import copy
import json
import subprocess
from pathlib import Path

ALLOWED = frozenset({"PROVIDER_CENSUS_STATUS.md", "automation/provider-census-status.json",
                     "ARCHITECTURE.md", "MEMORY.md"})
DISPLAY_ROOT = frozenset({"mediaEvidence", "mediaPositiveProviders", "mediaIdentityPendingQueue"})
DISPLAY_ROW = frozenset({"mediaResponseTier", "mediaPositiveLanes", "identityPendingLanes",
                         "mediaEvidenceFresh", "mediaLatestPositiveLanes",
                         "mediaLastObservedWitnesses"})
STATUS = "automation/provider-census-status.json"


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=root, text=True,
                                   stderr=subprocess.PIPE).strip()


def authoritative(state: dict) -> dict:
    if not isinstance(state, dict) or not isinstance(state.get("providers"), list):
        raise ValueError("invalid canonical Census")
    normalized = copy.deepcopy(state)
    for field in DISPLAY_ROOT:
        normalized.pop(field, None)
    for row in normalized["providers"]:
        if not isinstance(row, dict):
            raise ValueError("invalid Census row")
        for field in DISPLAY_ROW:
            row.pop(field, None)
    return normalized


def check(root: Path, source: str, remote: str) -> tuple[bool, str]:
    if not source or not remote or source == remote:
        return False, "no-concurrent-diff"
    try:
        git(root, "merge-base", "--is-ancestor", source, remote)
        changed = git(root, "diff", "--name-only", source, remote).splitlines()
        if not changed:
            return False, "empty-diff"
        if set(changed) - ALLOWED:
            return False, "executable-or-provider-source-changed"
        before = json.loads(git(root, "show", f"{source}:{STATUS}"))
        after = json.loads(git(root, "show", f"{remote}:{STATUS}"))
        if authoritative(before) != authoritative(after):
            return False, "census-source-or-diagnostic-authority-changed"
    except (subprocess.CalledProcessError, ValueError, json.JSONDecodeError):
        return False, "invalid-concurrent-authority"
    return True, "safe-display-only-concurrent-commit"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", required=True)
    ap.add_argument("--remote", required=True)
    ap.add_argument("--root", type=Path, default=Path.cwd())
    args = ap.parse_args()
    passed, reason = check(args.root, args.source, args.remote)
    print(f"FIELD_CURRENT_BYTES_CENSUS_CONCURRENT_PERSIST eligible={str(passed).lower()} reason={reason}")
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
