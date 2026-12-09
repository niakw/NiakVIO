#!/usr/bin/env python3
"""Verify actual pinned inputs on a mutable-main workflow_dispatch child.

The GitHub workflow event HEAD is the dispatch branch revision and can differ
from source_sha, which the official Android TV job deliberately checks out.
This verification is orchestration ONLY, never native media/content proof.
"""
from __future__ import annotations

import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

SHA = re.compile(r"[0-9a-f]{40}\Z")
IDENT = re.compile(r"[a-z0-9][a-z0-9-]{0,127}\Z")
ATTEST = re.compile(
    r"(?:\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+Z )?"
    r"FIELD_NATIVE_TARGET_SOURCE_ATTESTATION "
    r"source_sha=([0-9a-f]{40}) provider=([a-z0-9-]+) "
    r"fixture=([a-z0-9-]+) device=tv candidate=false"
    r"\Z"
)
WORKFLOW = ".github/workflows/native-corpus-device-targeted.yml"
NATIVE_STEP = "Execute six works across every provider in isolated Android TV emulator"


def verify_child(
    run: dict[str, Any],
    jobs: list[dict[str, Any]],
    resolve_log: str,
    *,
    source_sha: str,
    provider: str,
    fixture: str,
    run_id: int,
) -> tuple[bool, str]:
    if type(run_id) is not int or run_id <= 0 or not SHA.fullmatch(source_sha):
        return False, "invalid-request"
    if not IDENT.fullmatch(provider) or not IDENT.fullmatch(fixture):
        return False, "invalid-request"
    if run.get("id") != run_id or run.get("path") != WORKFLOW:
        return False, "different-child-workflow"
    if run.get("event") != "workflow_dispatch":
        return False, "different-child-event"
    if run.get("status") != "completed" or run.get("conclusion") not in (
        "success", "failure", "cancelled", "timed_out", "action_required",
    ):
        return False, "nonterminal-child"
    if not SHA.fullmatch(str(run.get("head_sha") or "")):
        return False, "invalid-child-event-head"
    if not isinstance(jobs,list):
        return False, "missing-jobs"
    resolve = [job for job in jobs if job.get("name") == "resolve"]
    if len(resolve) != 1 or resolve[0].get("conclusion") != "success":
        return False, "resolve-not-successful"
    steps=resolve[0].get("steps") or []
    if not any(step.get("name") == "Resolve selected devices and manifests"
               and step.get("conclusion") == "success" for step in steps):
        return False, "resolve-selection-not-proved"
    wanted=(source_sha,provider,fixture)
    found=[m.groups() for line in resolve_log.splitlines()
           if (m:=ATTEST.fullmatch(line.strip()))]
    if found != [wanted]:
        return False, "exact-source-selection-not-attested"
    prefix=f"native-corpus (tv, {fixture}, {provider}, "
    native=[job for job in jobs if str(job.get("name") or "").startswith(prefix)]
    if len(native) != 1:
        return False, "native-work-scope-mismatch"
    native_steps=native[0].get("steps") or []
    if not any(step.get("name") == "Checkout exact Niakvio generation"
               and step.get("conclusion") == "success" for step in native_steps):
        return False, "native-source-checkout-not-proved"
    if run["conclusion"] == "success":
        if native[0].get("conclusion") != "success":
            return False, "native-execution-not-successful"
        if not any(step.get("name") == NATIVE_STEP
                   and step.get("conclusion") == "success" for step in native_steps):
            return False, "native-reader-test-not-successful"
    return True, ("exact-pinned-child" if run["head_sha"]==source_sha
                  else "dispatch-head-drift-source-pinned")


class NoTokenRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_resolve_job_log(api_url: str, api_headers: dict[str,str]) -> str:
    """Follow official signed log redirects WITHOUT forwarding GITHUB_TOKEN."""
    parsed=urllib.parse.urlparse(api_url)
    if parsed.scheme!="https" or parsed.hostname!="api.github.com":
        raise ValueError("unapproved GitHub job-log endpoint")
    opener=urllib.request.build_opener(NoTokenRedirect())
    request=urllib.request.Request(api_url,headers=api_headers)
    try:
        with opener.open(request,timeout=35) as response:
            payload=response.read(12*1024*1024+1)
    except urllib.error.HTTPError as error:
        if error.code not in (302,307):
            raise
        location=error.headers.get("Location")
        parsed_target=urllib.parse.urlparse(location or "")
        host=(parsed_target.hostname or "").lower()
        approved=(host.endswith(".blob.core.windows.net")
                  or host.endswith(".actions.githubusercontent.com")
                  or host.endswith(".githubusercontent.com"))
        if parsed_target.scheme!="https" or not approved or not location:
            raise RuntimeError("untrusted GitHub log redirect") from error
        unsigned=urllib.request.Request(
            location,headers={"User-Agent":"niakvio-native-attestation/1"})
        with urllib.request.urlopen(unsigned,timeout=35) as response:
            payload=response.read(12*1024*1024+1)
    if len(payload)>12*1024*1024:
        raise ValueError("native resolve job log too large")
    return payload.decode("utf-8")
