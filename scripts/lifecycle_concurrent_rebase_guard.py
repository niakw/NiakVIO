#!/usr/bin/env python3
"""Fail closed unless concurrent main changes are diagnostic/learning only.

A previously fixed-point-validated provider transaction can be rebased over
these immutable nonpublication files. Any unknown change requires rebuilding
on current main; the guard never grants mutation or publication authority.
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAFE_FILES = frozenset({
    "MEMORY.md", "PROVIDER_CENSUS_STATUS.md",
    "automation/provider-census-status.json",
    "automation/provider-waf-browser-session-latest.json",
    "automation/provider-repair-difficulty-latest.json",
    "automation/provider-difficulty-evidence-v1.json",
    "docs/PROVIDER_REPAIR_DIFFICULTY.md",
    "engine_v2/scripts/learning-lab.mjs",
    "scripts/run_brain_learning_queue.py",
    "scripts/run_provider_fast_repair.py",
    "scripts/rank_provider_repair_difficulty.py",
    ".github/workflows/provider-census-sharded.yml",
    ".github/workflows/provider-fast-repair.yml",
})
SAFE_PREFIXES = (
    "automation/current-bytes-full-provider-census-",
    "automation/provider-census-sharded-",
    "automation/provider-waf-browser-session-",
    "tests/",
)
FORBIDDEN_PREFIXES = (
    "providers/", "provider-disabled/", "provider-bases/", "provider-old/",
)
FORBIDDEN_FILES = frozenset({
    "manifest.json", "vf/manifest.json",
    "no-anime/manifest.json", "vf-no-anime/manifest.json",
    "provider-overrides.json", "PROVENANCE.json", "provider_catalog.json",
    "provider-hubs.json", "provider-v3-materialization.json",
    "automation/provider-authority-status.json",
    "automation/provider-v3-static-knowledge.json",
    ".github/workflows/provider-disabled-lifecycle.yml",
})


def is_safe(path: str) -> bool:
    if not path or "\x00" in path or path.startswith("/") or ".." in Path(path).parts:
        return False
    if path in FORBIDDEN_FILES or path.startswith(FORBIDDEN_PREFIXES):
        return False
    return path in SAFE_FILES or path.startswith(SAFE_PREFIXES)


def safe_remote_changes(paths: list[str]) -> bool:
    return all(is_safe(path) for path in paths)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--base", required=True)
    p.add_argument("--remote", required=True)
    args = p.parse_args()
    cp = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", args.base, args.remote],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    paths = [line for line in cp.stdout.splitlines() if line]
    rejected = [item for item in paths if not is_safe(item)]
    if rejected:
        print(
            "FIELD_PROVIDER_LIFECYCLE_REBASE_GUARD safe=false "
            f"changed={len(paths)} rejected={','.join(rejected[:12])} "
            "action=restart-exact-current-main"
        )
        return 2
    print(
        "FIELD_PROVIDER_LIFECYCLE_REBASE_GUARD safe=true "
        f"changed={len(paths)} scope=diagnostic-learning-only "
        "provider_bytes_changed=false action=rebase-no-force"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
