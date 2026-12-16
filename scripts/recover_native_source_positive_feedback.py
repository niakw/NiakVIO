#!/usr/bin/env python3
"""Backfill completed official NuvioTV child evidence; NEVER replay media.

GitHub's GITHUB_TOKEN workflow_dispatch children may not produce reliable
workflow_run descendants. This exact-source-attested controller dispatches the
existing Brain feedback importer one completed child at a time, verifies
successful ingestion, then advances. No provider/manifest mutation authority.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from resolve_native_reader_execution_source import fetch_json, selected_source
from verify_source_pinned_native_child import read_resolve_job_log

SHA = re.compile(r"[0-9a-f]{40}\Z")
IDENT = re.compile(r"[a-z0-9][a-z0-9-]{0,95}\Z")


def require(ok: Any, reason: str) -> None:
    if not ok:
        raise ValueError(reason)


def validate_request(data: dict[str, Any]) -> list[dict[str, Any]]:
    require(data.get("schemaVersion") == 1
            and data.get("authority") == "completed-native-diagnostic-backfill-only"
            and data.get("providerMutationAuthority") is False
            and data.get("publicationAuthority") is False, "invalid recovery authority")
    event_head = data.get("eventHeadSha")
    require(isinstance(event_head, str) and SHA.fullmatch(event_head),
            "invalid immutable dispatch head")
    rows = data.get("runs")
    require(isinstance(rows, list) and 1 <= len(rows) <= 8,
            "recovery must be bounded")
    seen: set[int] = set()
    for row in rows:
        require(isinstance(row, dict), "bad child record")
        run_id = row.get("runId")
        require(type(run_id) is int and run_id > 0 and run_id not in seen,
                "duplicate or invalid native run")
        seen.add(run_id)
        for key in ("provider", "fixture"):
            require(isinstance(row.get(key), str) and IDENT.fullmatch(row[key]),
                    "invalid provider/fixture")
        require(isinstance(row.get("sourceSha"), str)
                and SHA.fullmatch(row["sourceSha"]), "invalid source pin")
        # Exact-head and dispatch-head-drift native runs are both valid:
        # only attest_run() may authorize import, after checking the completed
        # official job, artifact and exact selected source from the resolve log.
        # The previous sourceSha != eventHeadSha filter silently discarded
        # completed direct-head Neko/Dr. STONE proof before Brain ingestion.
        # Validation of request fields is NOT an execution-source attestation.
        # Reimporting an already-seen historical run is permitted only to
        # fill a specifically validated, still-missing diagnostic stage.
        # It never authorizes film identity, provider mutation or playback.
        expected = row.get("expectedNativeReaderStage")
        # A distinct exact-source diagnostic-only reader READY stage can be
        # recovered from an already ingested run after the ingestion contract
        # learned to preserve READY+video+selected Media3 audio with an
        # unverified terminal media transport. Neither stage certifies content.
        require(expected is None or expected in {
                    "hls_ready_identity_unverified",
                    "player_ready_transport_unverified",
                }, "invalid stage reclassification request")
    return rows


def api_headers(token: str) -> dict[str, str]:
    return {
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2026-03-10",
        "User-Agent": "niakvio-native-evidence-recovery/1",
    }


def attest_run(repo: str, token: str, row: dict[str, Any], event_head: str) -> None:
    base = f"https://api.github.com/repos/{repo}"
    run_id = row["runId"]
    run = fetch_json(f"{base}/actions/runs/{run_id}", token)
    require(run.get("id") == run_id and run.get("status") == "completed"
            and run.get("conclusion") in {"success", "failure"}
            and run.get("head_sha") == event_head
            and run.get("head_repository", {}).get("full_name") == repo,
            "native run is missing, nonterminal or not from expected source")
    jobs = fetch_json(f"{base}/actions/runs/{run_id}/jobs?per_page=100", token).get("jobs") or []
    resolve = [job for job in jobs if job.get("name") == "resolve"
               and job.get("conclusion") == "success"]
    require(len(resolve) == 1, "missing successful exact-source resolve job")
    native = [job for job in jobs if str(job.get("name") or "").startswith(
        f"native-corpus (tv, {row['fixture']}, {row['provider']}, ")]
    require(len(native) == 1 and native[0].get("status") == "completed",
            "expected official TV provider/fixture did not finish")
    log = read_resolve_job_log(
        f"{base}/actions/jobs/{resolve[0]['id']}/logs", api_headers(token))
    selected, reason = selected_source(run, jobs, log, event_head)
    require(selected == row["sourceSha"], "native child executed other provider bytes")
    art = fetch_json(f"{base}/actions/runs/{run_id}/artifacts?per_page=100", token)
    names = [x.get("name") for x in art.get("artifacts") or []
             if x.get("expired") is False and x.get("size_in_bytes", 0) > 0
             and str(x.get("name") or "").startswith(f"native-corpus-tv-{row['provider']}-")
             and str(x.get("name") or "").endswith(f"-{row['fixture']}-{run_id}")]
    require(len(names) == 1, "expected sanitized official TV artifact unavailable")
    print(f"FIELD_NATIVE_FEEDBACK_BACKFILL_ATTESTED run={run_id} "
          f"provider={row['provider']} fixture={row['fixture']} "
          f"reason={reason} completed_native=true source_pinned=true "
          "mutation=false publication=false", flush=True)


def observed_in_main(repo: str, token: str, row: dict[str, Any]) -> bool:
    url = f"https://api.github.com/repos/{repo}/contents/automation/brain-android-tv-emulator-history.json?ref=main"
    try:
        document = fetch_json(url, token)
        if document.get("encoding") != "base64":
            return False
        state = json.loads(base64.b64decode(document["content"]).decode("utf-8"))
    except (ValueError, KeyError, TypeError, urllib.error.HTTPError):
        return False
    if state.get("authority") != "official-android-tv-emulator-diagnostic-only":
        raise ValueError("untrusted native Brain observation ledger")
    return any(
        isinstance(x, dict)
        and str(x.get("nativeRunId")) == str(row["runId"])
        and x.get("provider") == row["provider"]
        and x.get("fixture") == row["fixture"]
        and x.get("sourceNiakvioSha") == row["sourceSha"]
        and (row.get("expectedNativeReaderStage") is None
             or x.get("nativeReaderStage") == row["expectedNativeReaderStage"])
        and all(x.get(k) is False for k in (
            "proofAuthority", "nativePlaybackAuthority",
            "publicationAuthority", "providerMutationAuthority"))
        for x in state.get("rows") or [])


def dispatch_and_observe(repo: str, token: str, row: dict[str, Any],
                         event_head: str) -> None:
    base = f"https://api.github.com/repos/{repo}"
    payload = {
        "ref": "main", "return_run_details": True,
        "inputs": {
            "native_run_id": str(row["runId"]),
            "native_event_head_sha": event_head,
        },
    }
    req = urllib.request.Request(
        base + "/actions/workflows/brain-android-tv-emulator-feedback.yml/dispatches",
        data=json.dumps(payload).encode("utf-8"),
        headers=api_headers(token), method="POST")
    with urllib.request.urlopen(req, timeout=35) as response:
        result = json.load(response)
    feedback_id = result.get("workflow_run_id")
    require(type(feedback_id) is int and feedback_id > 0,
            "feedback dispatch did not return verifiable run")
    print(f"FIELD_NATIVE_FEEDBACK_BACKFILL_DISPATCH native={row['runId']} "
          f"feedback_run={feedback_id}", flush=True)
    started = time.monotonic()
    deadline = started + 13 * 60
    while time.monotonic() < deadline:
        try:
            run = fetch_json(f"{base}/actions/runs/{feedback_id}", token)
        except urllib.error.HTTPError as error:
            if error.code == 404 and time.monotonic() - started < 120:
                time.sleep(8)
                continue
            raise
        require(run.get("id") == feedback_id
                and run.get("name") == "BRAIN - Android TV Emulator Feedback"
                and run.get("event") == "workflow_dispatch",
                "unexpected feedback workflow dispatched")
        if run.get("status") == "completed":
            require(run.get("conclusion") == "success",
                    "exact native feedback importer did not complete successfully")
            # Give GitHub's repository-contents endpoint a small bounded window
            # after the successful workflow push to expose the new ledger.
            for _ in range(10):
                if observed_in_main(repo, token, row):
                    print(f"FIELD_NATIVE_FEEDBACK_BACKFILL_PERSISTED "
                          f"run={row['runId']} provider={row['provider']} "
                          "native_identity_certified=false provider_repairs=0", flush=True)
                    return
                time.sleep(5)
            raise RuntimeError("feedback was green but exact native Brain evidence absent")
        time.sleep(15)
    raise RuntimeError("feedback importer exceeded bounded execution budget")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trigger", type=Path, required=True)
    ap.add_argument("--repository", required=True)
    args = ap.parse_args()
    require(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repository),
            "invalid repository")
    request = json.loads(args.trigger.read_text(encoding="utf-8"))
    rows = validate_request(request)
    token = os.environ.get("GH_TOKEN", "")
    require(bool(token), "missing authorized read/actions token")
    for row in rows:
        attest_run(args.repository, token, row, request["eventHeadSha"])
        if observed_in_main(args.repository, token, row):
            print(f"FIELD_NATIVE_FEEDBACK_BACKFILL_SKIP run={row['runId']} "
                  "reason=already_in_exact_source_brain_memory", flush=True)
            continue
        dispatch_and_observe(args.repository, token, row, request["eventHeadSha"])
    print(f"FIELD_NATIVE_FEEDBACK_BACKFILL_COMPLETE runs={len(rows)} "
          "media_replays=0 mutation=false publication=false", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
