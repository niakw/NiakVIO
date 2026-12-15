#!/usr/bin/env python3
"""Backfill ONE missed real NuvioTV artifact, without replay or proof promotion."""
from __future__ import annotations
import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Callable

SHA = re.compile(r"[0-9a-f]{40}\Z")
RUN = re.compile(r"[0-9]{8,20}\Z")
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")

def persisted_runs(ledger: dict[str, Any]) -> set[str]:
    if not (isinstance(ledger, dict) and ledger.get("schemaVersion") == 1
            and ledger.get("authority") == "official-android-tv-emulator-diagnostic-only"
            and ledger.get("primaryClient") == "tv"):
        raise ValueError("untrusted native TV history")
    return {
        str(row.get("nativeRunId"))
        for row in (ledger.get("rows") or [])[:3000]
        if isinstance(row, dict)
        and RUN.fullmatch(str(row.get("nativeRunId") or ""))
        and SHA.fullmatch(str(row.get("sourceNiakvioSha") or ""))
        and all(row.get(k) is False for k in (
            "proofAuthority", "publicationAuthority",
            "nativePlaybackAuthority", "providerMutationAuthority"
        ))
    }

def choose(repo: str, ledger: dict[str, Any], fetch: Callable[[str], dict],
           *, skip: str = "", max_probes: int = 30) -> dict[str, str] | None:
    if not REPO.fullmatch(repo) or (skip and not RUN.fullmatch(skip)):
        raise ValueError("invalid bounded source identity")
    observed = persisted_runs(ledger)
    runs = fetch(f"repos/{repo}/actions/workflows/native-corpus-device-targeted.yml/runs?per_page=100").get("workflow_runs")
    if not isinstance(runs, list):
        raise ValueError("no authoritative native workflow run list")
    eligible = []
    for row in runs:
        if not isinstance(row, dict):
            continue
        run = row.get("id")
        sha = str(row.get("head_sha") or "")
        origin = row.get("head_repository")
        if (type(run) is int and RUN.fullmatch(str(run))
                and str(run) not in observed and str(run) != skip
                and row.get("name") == "NATIVE - Device Corpus Tests"
                and row.get("event") in {"workflow_dispatch", "push"}
                and row.get("status") == "completed"
                and row.get("head_branch") == "main"
                and isinstance(origin, dict) and origin.get("full_name") == repo
                and SHA.fullmatch(sha)):
            eligible.append((run, sha))
    for run, sha in sorted(eligible, reverse=True)[:max(1, min(30, max_probes))]:
        archive = fetch(f"repos/{repo}/actions/runs/{run}/artifacts").get("artifacts")
        if not isinstance(archive, list):
            raise ValueError("missing official GitHub artifact list")
        exact = [a for a in archive if isinstance(a, dict)
                 and a.get("expired") is False
                 and isinstance(a.get("name"), str)
                 and a["name"].startswith("native-corpus-tv-")
                 and a["name"].endswith("-" + str(run))]
        if len(exact) > 1:
            raise ValueError("ambiguous native TV artifacts")
        if len(exact) == 1:
            return {"native_run_id": str(run), "native_event_head_sha": sha}
    return None

def github_fetch(endpoint: str) -> dict:
    p = subprocess.run(["gh", "api", endpoint], capture_output=True, text=True,
                       timeout=30, check=False)
    if p.returncode != 0:
        raise RuntimeError("GitHub metadata retrieval failed")  # no private URL/log leak
    data = json.loads(p.stdout)
    if not isinstance(data, dict):
        raise ValueError("invalid GitHub metadata shape")
    return data

def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--repository", required=True)
    p.add_argument("--history", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--skip", default="")
    args = p.parse_args()
    ledger = json.loads(args.history.read_text(encoding="utf-8"))
    row = choose(args.repository, ledger, github_fetch, skip=args.skip)
    if row is None:
        args.output.unlink(missing_ok=True)
        print("FIELD_BRAIN_NATIVE_TV_BACKFILL status=no_eligible_exact_archive")
        return 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(row, sort_keys=True) + "\n", encoding="utf-8")
    print("FIELD_BRAIN_NATIVE_TV_BACKFILL status=selected run=" + row["native_run_id"]
          + " model_executed=false media_replay=false provider_mutation=false")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
