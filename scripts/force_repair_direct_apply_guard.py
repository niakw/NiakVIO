#!/usr/bin/env python3
"""Fail closed: only exact-SHA accepted Brain winners can enter FORCE capture.

A green aggregate gate or diagnostic progression is not a provider repair.
This helper grants candidate-capture eligibility, never playback proof.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

SHA40 = re.compile(r"^[a-f0-9]{40}$")
PROVIDER = re.compile(r"^[a-z0-9][a-z0-9_-]{0,95}$")


def canon(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def ids(rows: Any, key: str | None = None) -> set[str] | None:
    if not isinstance(rows, list) or not rows:
        return None
    result: set[str] = set()
    for row in rows:
        if key is not None:
            if not isinstance(row, dict):
                return None
            row = row.get(key)
        if not isinstance(row, str):
            return None
        provider = canon(row)
        if not PROVIDER.fullmatch(provider) or provider in result:
            return None
        result.add(provider)
    return result


def accepted_canonical(report: Any, sha: str) -> bool:
    if not isinstance(report, dict) or not SHA40.fullmatch(sha):
        return False
    exp = report.get("experienceMemory")
    if not isinstance(exp, dict) or exp.get("sourceSha") != sha:
        return False
    count = report.get("acceptedRepairCount")
    if type(count) is not int or count < 1:
        return False
    accepted = ids(report.get("acceptedRepairs"), "provider")
    compiled = ids(report.get("acceptedProgramCompiledProviders"))
    return bool(accepted and compiled and len(accepted) == count and accepted <= compiled)


def accepted_external(application: Any, sha: str, csv: str) -> bool:
    if not isinstance(application, dict) or not SHA40.fullmatch(sha):
        return False
    expected = ids(csv.split(",") if csv.strip() else [])
    applied = ids(application.get("appliedProviders"))
    records = ids(application.get("applied"), "provider")
    if not expected or not applied or not records or expected != applied or expected != records:
        return False
    if application.get("currentSha") != sha or application.get("appliedProviderCount") != len(expected):
        return False
    if not isinstance(application.get("changedFiles"), list) or not application["changedFiles"]:
        return False
    if application.get("publicationAuthority") is not False or application.get("proofAuthority") is not False:
        return False
    return True


def acceptance_source(report: Any, application: Any, sha: str, external_csv: str) -> str:
    if accepted_external(application, sha, external_csv):
        return "external"
    if accepted_canonical(report, sha):
        return "canonical"
    return "none"


def load(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError, UnicodeError):
        return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--external-accepted", default="")
    parser.add_argument("--external-application", required=True, type=Path)
    args = parser.parse_args()
    print(acceptance_source(
        load(args.report), load(args.external_application),
        args.source_sha.strip().casefold(), args.external_accepted,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
