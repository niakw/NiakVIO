#!/usr/bin/env python3
"""Resolve a native reader's EXECUTED source, not its mutable dispatch event HEAD.

A workflow_dispatch on main may execute explicit inputs.source_sha. The resolve
job's bounded attestation and native matrix checkout must agree before the
Brain can associate sanitized results with a provider artifact.
This grants diagnostic provenance only, never playback or repair authority.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Any

from verify_source_pinned_native_child import read_resolve_job_log

SHA = re.compile(r"[0-9a-f]{40}\Z")
ATTEST = re.compile(
    r"(?:\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+Z )?"
    r"FIELD_NATIVE_TARGET_SOURCE_ATTESTATION "
    r"source_sha=([0-9a-f]{40}) provider=([a-z0-9-]+) "
    r"fixture=([a-z0-9-]+) device=tv candidate=(false|true)\Z"
)


def selected_source(run: dict[str, Any], jobs: list[dict[str, Any]],
                    resolve_log: str, expected_head: str) -> tuple[str, str]:
    head = str(run.get("head_sha") or "")
    if (not SHA.fullmatch(expected_head) or head != expected_head
            or run.get("name") != "NATIVE - Device Corpus Tests"
            or run.get("path") != ".github/workflows/native-corpus-device-targeted.yml"
            or run.get("event") not in {"workflow_dispatch", "push"}
            or run.get("head_branch") != "main"):
        raise ValueError("untrusted native run or event head")
    if run["event"] == "push":
        return head, "push-head"
    # Only the resolver (not user-provided provider output) can attest the pin.
    lines = [line.strip() for line in resolve_log.splitlines()]
    matches = [m.groups() for line in lines if (m := ATTEST.fullmatch(line))]
    if not matches:
        if any("FIELD_NATIVE_TARGET_SOURCE_ATTESTATION " in line
               and "\x1b[" not in line for line in lines):
            raise ValueError("malformed source attestation")
        return head, "dispatch-head-no-exact-fixture"
    if len(matches) != 1:
        raise ValueError("duplicate or conflicting source attestations")
    source_sha, provider, fixture, candidate = matches[0]
    resolves = [job for job in jobs if job.get("name") == "resolve"]
    if len(resolves) != 1 or resolves[0].get("conclusion") != "success":
        raise ValueError("native resolver not successful")
    if not any(step.get("name") == "Resolve selected devices and manifests"
               and step.get("conclusion") == "success"
               for step in (resolves[0].get("steps") or [])):
        raise ValueError("native fixture resolution not executed")
    prefix = f"native-corpus (tv, {fixture}, {provider}, "
    native = [job for job in jobs if str(job.get("name") or "").startswith(prefix)]
    if len(native) != 1:
        raise ValueError("native job does not match attested provider/fixture")
    if not any(step.get("name") == "Checkout exact Niakvio generation"
               and step.get("conclusion") == "success"
               for step in (native[0].get("steps") or [])):
        raise ValueError("attested source not checked out by native job")
    # Candidates are governed by a separate rematerialization provenance gate.
    # Do not silently relax that gate by reinterpreting their event SHA.
    if candidate == "true":
        if source_sha != head:
            raise ValueError("candidate execution source differs from event head")
        return head, "isolated-candidate-head"
    return source_sha, ("exact-pinned-native-source" if source_sha != head
                        else "native-source-equals-head")


def fetch_json(url: str, token: str) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "User-Agent": "niakvio-native-reader-source/1",
    })
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repository", required=True)
    ap.add_argument("--run-id", type=int, required=True)
    ap.add_argument("--event-head", required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repository):
        raise SystemExit("invalid repository")
    if args.run_id <= 0 or not SHA.fullmatch(args.event_head):
        raise SystemExit("invalid native run source parameters")
    token = os.environ.get("GH_TOKEN", "")
    if not token:
        raise SystemExit("missing actions read token")
    base = f"https://api.github.com/repos/{args.repository}"
    run = fetch_json(f"{base}/actions/runs/{args.run_id}", token)
    if run.get("id") != args.run_id:
        raise SystemExit("wrong native run id")
    jobs = fetch_json(f"{base}/actions/runs/{args.run_id}/jobs?per_page=100", token).get("jobs") or []
    resolves = [job for job in jobs if job.get("name") == "resolve"]
    resolve_log = ""
    if len(resolves) == 1 and resolves[0].get("conclusion") == "success":
        headers = {"Accept": "application/vnd.github+json",
                   "Authorization": "Bearer " + token,
                   "User-Agent": "niakvio-native-reader-source/1"}
        resolve_log = read_resolve_job_log(
            f"{base}/actions/jobs/{resolves[0]['id']}/logs", headers)
    sha, reason = selected_source(run, jobs, resolve_log, args.event_head)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("a", encoding="utf-8") as out:
        out.write(f"sha={sha}\nreason={reason}\n")
    print(f"FIELD_BRAIN_NATIVE_EXECUTION_SOURCE run={args.run_id} "
          f"head_differs={str(sha != args.event_head).lower()} reason={reason} "
          "proof_authority=false provider_mutation=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
