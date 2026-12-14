#!/usr/bin/env python3
"""Backfill ONE completed, source-qualified native ProviderBase candidate.

Never starts an emulator, changes provider bytes, or labels a Brain LLM repair.
The existing official TV feedback workflow remains the sole diagnostic writer.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Any

SHA40=re.compile(r"[a-f0-9]{40}\Z")
SHA64=re.compile(r"[a-f0-9]{64}\Z")
IDENT=re.compile(r"[a-z][a-z0-9-]{1,79}\Z")
FIXTURE=re.compile(r"[a-z0-9][a-z0-9-]{0,95}\Z")
RUN=re.compile(r"[0-9]{8,20}\Z")
AUTHORITY="completed-qualified-providerbase-native-diagnostic-backfill-only"


def load(path: Path) -> dict:
    obj=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(obj,dict):
        raise ValueError("untrusted JSON payload")
    return obj


def exact(value: Any, pattern: re.Pattern) -> bool:
    return type(value) is str and bool(pattern.fullmatch(value))


def validate(req: dict, qualification: dict, history: dict | None) -> dict | None:
    if (req.get("schemaVersion")!=1 or req.get("authority")!=AUTHORITY
        or type(req.get("runId")) is not int or req["runId"]<=0
        or not exact(req.get("provider"),IDENT)
        or not exact(req.get("fixture"),FIXTURE)
        or not exact(req.get("eventHeadSha"),SHA40)
        or not exact(req.get("candidateJsSha256"),SHA64)
        or not exact(req.get("publishedBaselineJsSha256"),SHA64)
        or not exact(req.get("sourceQualificationRunId"),RUN)
        or req["candidateJsSha256"]==req["publishedBaselineJsSha256"]
        or any(req.get(k) is not False for k in (
            "publicationAuthority","providerMutationAuthority",
            "nativePlaybackAuthority"))):
        raise ValueError("bad bounded ProviderBase recovery authority")
    if (qualification.get("schemaVersion")!=1
        or qualification.get("authority")!="source-retest-only"
        or any(qualification.get(k) is not False for k in (
            "publicationAuthority","providerMutationAuthority","nativePlaybackAuthority"))
        or not isinstance(qualification.get("rows"),list)
        or type(qualification.get("rowCount")) is not int
        or qualification["rowCount"]!=len(qualification["rows"])
        or len(qualification["rows"])>256):
        raise ValueError("untrusted source qualification registry")
    matched=[row for row in qualification["rows"] if isinstance(row,dict)
             and row.get("providerId")==req["provider"]
             and row.get("candidateJsSha256")==req["candidateJsSha256"]
             and row.get("publishedBaselineSha256")==req["publishedBaselineJsSha256"]
             and row.get("sourceRunId")==req["sourceQualificationRunId"]
             and row.get("sourceRetestStatus")=="FULL OK"
             and row.get("qualification")=="source-remat-retest-identity-only"
             and row.get("generatedByBrainProgram") is False
             and row.get("generatedByProviderBase") is True
             and row.get("officialNativeExecutionProven") is False
             and all(row.get(k) is False for k in (
                 "publicationAuthority","providerMutationAuthority",
                 "nativePlaybackAuthority"))]
    if len(matched)!=1:
        raise ValueError("candidate is not uniquely qualified on source")
    if history is not None:
        if (history.get("schemaVersion")!=1
            or history.get("authority")!="native-providerbase-qualified-candidate-diagnostic-only"
            or any(history.get(k) is not False for k in (
                "publicationAuthority","providerMutationAuthority",
                "nativePlaybackAuthority"))
            or not isinstance(history.get("rows"),list)):
            raise ValueError("untrusted native ProviderBase history")
        previous=[row for row in history["rows"] if isinstance(row,dict)
                  and str(row.get("nativeRunId"))==str(req["runId"])]
        if previous:
            if len(previous)!=1 or previous[0].get("provider")!=req["provider"] \
                or previous[0].get("candidateJsSha256")!=req["candidateJsSha256"] \
                or previous[0].get("nativeFixture")!=req["fixture"] \
                or previous[0].get("functionalRepairCertified") is not False:
                raise ValueError("conflicting recovered candidate history")
            return None
    return req


def headers(token: str) -> dict:
    return {"Authorization":"Bearer "+token,
            "Accept":"application/vnd.github+json",
            "X-GitHub-Api-Version":"2026-03-10",
            "User-Agent":"niakvio-qualified-native-candidate-backfill/1"}


def api(url: str, token: str, data: dict | None=None) -> dict:
    req=urllib.request.Request(
        url, data=None if data is None else json.dumps(data).encode("utf-8"),
        headers={**headers(token),**({"Content-Type":"application/json"} if data is not None else {})},
        method="POST" if data is not None else "GET",
    )
    with urllib.request.urlopen(req,timeout=35) as response:
        raw=response.read(5_000_000)
    if not raw:
        return {}
    content=json.loads(raw)
    if not isinstance(content,dict):
        raise ValueError("unexpected GitHub API document")
    return content


def run(repository: str, request: Path, qualification: Path,
        history: Path, token: str, output: Path | None=None) -> bool:
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+",repository) or not token:
        raise ValueError("missing trusted repository credentials")
    item=validate(load(request),load(qualification),
                  load(history) if history.is_file() else None)
    if item is None:
        print("FIELD_BRAIN_PROVIDERBASE_RECOVERY status=already_persisted")
        return False
    base=f"https://api.github.com/repos/{repository}"
    rid=item["runId"]
    current=api(f"{base}/actions/runs/{rid}",token)
    if (current.get("id")!=rid
        or current.get("name")!="NATIVE - Device Corpus Tests"
        or current.get("event") not in {"push","workflow_dispatch"}
        or current.get("status")!="completed"
        or current.get("conclusion") not in {"failure","success"}
        or current.get("head_sha")!=item["eventHeadSha"]
        or (current.get("head_repository") or {}).get("full_name")!=repository):
        raise ValueError("native run provenance/terminal attestation mismatch")
    found=api(f"{base}/actions/runs/{rid}/artifacts?per_page=100",token)
    expected=(f"native-candidate-tv-{item['provider']}-{item['fixture']}-{rid}")
    artifacts=[a for a in found.get("artifacts") or [] if isinstance(a,dict)
               and a.get("name")==expected
               and a.get("expired") is False
               and type(a.get("size_in_bytes")) is int
               and a["size_in_bytes"]>0]
    if len(artifacts)!=1:
        raise ValueError("missing unique unexpired native candidate artifact")
    api(f"{base}/actions/workflows/brain-android-tv-emulator-feedback.yml/dispatches",
        token,{"ref":"main","return_run_details":True,"inputs":{
            "candidate_run_id":str(rid),
            "candidate_source_sha":item["eventHeadSha"],
        }})
    if output is not None:
        with output.open("a",encoding="utf-8") as file:
            file.write("dispatched=true\n")
    print(f"FIELD_BRAIN_PROVIDERBASE_RECOVERY status=dispatched run={rid} "+
          f"provider={item['provider']} official_tv_artifact=true "+
          "replay_media=false brain_mutation=false native_certified=false publication=false")
    return True


def main() -> None:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repository",required=True)
    p.add_argument("--request",type=Path,required=True)
    p.add_argument("--qualification",type=Path,required=True)
    p.add_argument("--history",type=Path,required=True)
    args=p.parse_args()
    run(args.repository,args.request,args.qualification,args.history,
        os.environ.get("GH_TOKEN",""),
        Path(os.environ["GITHUB_OUTPUT"]) if os.environ.get("GITHUB_OUTPUT") else None)


if __name__=="__main__":
    main()
