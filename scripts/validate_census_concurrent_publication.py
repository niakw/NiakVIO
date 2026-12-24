#!/usr/bin/env python3
"""Allow only source-authority-identical display commits above a tested census SHA."""
from __future__ import annotations
import argparse
import copy
import json
import re
import subprocess
from pathlib import Path

LEARN_HANDOFF = "automation/provider-repair-learn-handoff-v1.json"
ALLOWED = frozenset({"PROVIDER_CENSUS_STATUS.md", "automation/provider-census-status.json",
                     "ARCHITECTURE.md", "MEMORY.md", LEARN_HANDOFF,
                     "availability-history.json", "availability-report.json",
                     "automation/PROVIDER-HISTORY-MATRIX.md",
                     "automation/provider-history-matrix.json"})
PROVIDER_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,95}$")
LEARN_REASONS = frozenset({"target-not-verified", "brain-strategy-exhausted",
                           "brain-unresolved", "lost-upstream-positive",
                           "remat-candidate-unverified"})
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


def diagnostic_learning_handoff(data: object) -> bool:
    """Accept only a bounded LEARN-only, explicitly non-publishing ledger.

    This registry is not provider/Core source or Census authority. Restrict its
    concurrent change to sanitized LEARN debt, including source-attributed
    negative experiments; never let a newly added publication permission pass.
    """
    if not isinstance(data, dict) or set(data) != {
        "schemaVersion", "policy", "providerCount", "providers", "publicationAllowed"
    }:
        return False
    providers = data.get("providers")
    if (type(data.get("schemaVersion")) is not int or data["schemaVersion"] != 1
            or data.get("publicationAllowed") is not False
            or not isinstance(providers, dict)
            or type(data.get("providerCount")) is not int
            or len(providers) != data["providerCount"]
            or len(providers) > 1024):
        return False
    for provider, row in providers.items():
        if (not isinstance(provider, str) or not PROVIDER_ID.fullmatch(provider)
                or not isinstance(row, dict)
                or row.get("owner") != "LEARN"
                or row.get("status") != "pending"
                or row.get("reason") not in LEARN_REASONS
                or row.get("publicationAllowed") is not False):
            return False
    return True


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
        if LEARN_HANDOFF in changed:
            prior_learning = json.loads(git(root, "show", f"{source}:{LEARN_HANDOFF}"))
            current_learning = json.loads(git(root, "show", f"{remote}:{LEARN_HANDOFF}"))
            if not (diagnostic_learning_handoff(prior_learning)
                    and diagnostic_learning_handoff(current_learning)):
                return False, "learning-handoff-authority-changed"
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
