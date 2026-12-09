#!/usr/bin/env python3
"""Backfill missed native-reader learning imports from completed TV artifacts.

Run the EXISTING LEARN - Native Reader Sync workflow only for source-attested
official TV runs not yet present in the shared Learning memory branch. Never
replay providers; import sanitized diagnoses only. Serialize each writer.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from recover_native_source_positive_feedback import (
    api_headers, attest_run, fetch_json, require, validate_request,
)

LEARNING_BRANCH = "brain-learning/proposals"


def learned_run_ids(repository: str, token: str) -> set[str]:
    path = "engine_v2/learning/latest.json"
    url = (f"https://api.github.com/repos/{repository}/contents/{path}"
           f"?ref={LEARNING_BRANCH}")
    data = fetch_json(url, token)
    # The Learning state has already exceeded GitHub Contents' 1 MiB inline
    # encoding limit (roughly 23 MiB across many native/Brain experiments).
    # Read its immutable Git blob by the content SHA instead of treating a
    # large, valid memory file as nonexistent or loading mutable raw URLs.
    if data.get("encoding") != "base64":
        content_sha = data.get("sha")
        expected_bytes = data.get("size")
        require(data.get("type") == "file"
                and isinstance(content_sha, str)
                and len(content_sha) == 40
                and all(v in "0123456789abcdef" for v in content_sha)
                and type(expected_bytes) is int
                and 0 < expected_bytes <= 64 * 1024 * 1024,
                "invalid large Learning state blob reference")
        blob = fetch_json(
            f"https://api.github.com/repos/{repository}/git/blobs/{content_sha}",
            token,
        )
        require(blob.get("sha") == content_sha
                and blob.get("encoding") == "base64"
                and blob.get("size") == expected_bytes,
                "Git blob does not match immutable Learning file")
        data = blob
    require(data.get("encoding") == "base64", "unreadable Learning blob")
    raw = base64.b64decode(data.get("content") or "")
    require(0 < len(raw) <= 64 * 1024 * 1024, "unsafe Learning memory size")
    state = json.loads(raw.decode("utf-8"))
    require(state.get("productionWritesAllowed") is False
            and state.get("publicationAllowed") is False,
            "learning branch unexpectedly carries production authority")
    memory = state.get("nativeReaderRepairMemory") or {}
    failures = memory.get("readerLearningFailures") or {}
    return {
        str(v) for v in failures.get("importedRunIds") or []
        if str(v).isdigit()
    }


def import_learning(repository: str, token: str,
                    row: dict[str, Any]) -> None:
    base = f"https://api.github.com/repos/{repository}"
    payload = {
        "ref": "main",
        "return_run_details": True,
        "inputs": {"run_id": str(row["runId"])},
    }
    request = urllib.request.Request(
        base + "/actions/workflows/native-reader-learning-sync.yml/dispatches",
        data=json.dumps(payload).encode("utf-8"),
        headers=api_headers(token), method="POST",
    )
    with urllib.request.urlopen(request, timeout=35) as response:
        result = json.load(response)
    run_id = result.get("workflow_run_id")
    require(type(run_id) is int and run_id > 0,
            "Learning dispatch did not return verifiable run ID")
    print(f"FIELD_NATIVE_LEARNING_BACKFILL_DISPATCH native={row['runId']} "
          f"sync_run={run_id}", flush=True)

    begin = time.monotonic()
    deadline = begin + 18 * 60
    while time.monotonic() < deadline:
        try:
            run = fetch_json(f"{base}/actions/runs/{run_id}", token)
        except urllib.error.HTTPError as error:
            if error.code == 404 and time.monotonic() - begin < 120:
                time.sleep(8)
                continue
            raise
        require(run.get("id") == run_id
                and run.get("name") == "LEARN - Native Reader Sync"
                and run.get("event") == "workflow_dispatch",
                "wrong Learning child was dispatched")
        if run.get("status") == "completed":
            require(run.get("conclusion") == "success",
                    "native reader Learning import did not finish successfully")
            for _ in range(12):
                if str(row["runId"]) in learned_run_ids(repository, token):
                    print(
                        f"FIELD_NATIVE_LEARNING_BACKFILL_PERSISTED "
                        f"run={row['runId']} provider={row['provider']} "
                        "branch=brain-learning/proposals mutation=false "
                        "native_certifications=0", flush=True,
                    )
                    return
                time.sleep(5)
            raise RuntimeError("Learning was green but exact run absent in branch memory")
        time.sleep(15)
    raise RuntimeError("bounded Learning import timed out")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repository", required=True)
    ap.add_argument("--trigger", type=Path, required=True)
    args = ap.parse_args()
    require("/" in args.repository
            and len(args.repository.split("/")) == 2,
            "invalid repository")
    request = json.loads(args.trigger.read_text(encoding="utf-8"))
    rows = validate_request(request)
    token = os.environ.get("GH_TOKEN", "")
    require(bool(token), "missing authorized read/actions token")
    for row in rows:
        # Even if the main Brain ledger has progressed, never absorb unverified
        # run IDs from a separate trust source.
        attest_run(args.repository, token, row, request["eventHeadSha"])
        if str(row["runId"]) in learned_run_ids(args.repository, token):
            print(
                f"FIELD_NATIVE_LEARNING_BACKFILL_SKIP run={row['runId']} "
                "reason=already_in_exact_reader_learning_memory", flush=True,
            )
            continue
        import_learning(args.repository, token, row)
    print(
        f"FIELD_NATIVE_LEARNING_BACKFILL_COMPLETE runs={len(rows)} "
        "media_replays=0 provider_mutations=0 native_certifications=0",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
