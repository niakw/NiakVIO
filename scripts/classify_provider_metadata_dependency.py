#!/usr/bin/env python3
"""Compare the SAME published provider JS with and without host TMDB bootstrap.

No credentials, streams, signed URLs, titles, response bodies, or headers in
the published diagnostic; this is a causal harness probe, never native proof.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

SHA40 = re.compile(r"[a-f0-9]{40}")
SHA64 = re.compile(r"[a-f0-9]{64}")
IDENT = re.compile(r"[a-z0-9][a-z0-9_-]{0,95}")
FIXTURE = re.compile(r"[a-z0-9][a-z0-9-]{0,95}")


def classify(a: dict, b: dict, *, source_sha: str, configured: bool) -> dict:
    if not SHA40.fullmatch(source_sha):
        raise ValueError("invalid exact source SHA")
    for item in (a, b):
        if not isinstance(item, dict):
            raise ValueError("both controls are required")
        if item.get("sourceNiakvioSha") != source_sha:
            raise ValueError("not exact NiakVIO source")
        if not SHA64.fullmatch(str(item.get("providerArtifactSha256") or "")):
            raise ValueError("invalid exact provider bytes")
        if not IDENT.fullmatch(str(item.get("provider") or "")):
            raise ValueError("invalid provider")
        if not FIXTURE.fullmatch(str(item.get("fixture") or "")):
            raise ValueError("invalid fixture")
        for field in ("proofAuthority", "nativePlaybackAuthority", "publicationAuthority",
                      "rawAddressRetained", "headersRetained", "bodyRetained"):
            if item.get(field) is not False:
                raise ValueError("unsafe sidecar authority: " + field)
        if item.get("workerOk") is not True:
            raise ValueError("failed control worker must not be interpreted as zero")
        if type(item.get("streamCount")) is not int or not 0 <= item["streamCount"] <= 40:
            raise ValueError("invalid exact worker result count")
    for key in ("provider", "fixture", "providerArtifactSha256", "sourceNiakvioSha"):
        if a[key] != b[key]:
            raise ValueError("different source/identity across controls: " + key)

    present, absent = a["streamCount"], b["streamCount"]
    if not configured:
        reason = "tmdb_bootstrap_unavailable_environment"
    elif present > 0 and absent == 0:
        reason = "title_metadata_bootstrap_required"
    elif present > 0 and absent > 0:
        reason = "bootstrap_not_required_for_this_positive"
    elif present == 0 and absent == 0:
        reason = "both_contexts_zero"
    else:
        reason = "context_inversion_unresolved"
    return {
        "schemaVersion": 1,
        "provider": a["provider"],
        "fixture": a["fixture"],
        "sourceNiakvioSha": source_sha,
        "providerArtifactSha256": a["providerArtifactSha256"],
        "metadataConfigured": configured,
        "withMetadataStreamCount": present,
        "withoutMetadataStreamCount": absent,
        "causalClass": reason,
        "comparisonScope": "two_exact_qualified_and_unqualified_node_workers",
        "clientRuntime": "node_worker_tv_profile_not_android_tv",
        "nativePlaybackAuthority": False,
        "identityProofAuthority": False,
        "providerMutationAuthority": False,
        "publicationAuthority": False,
        "proofAuthority": False,
        "rawAddressRetained": False,
        "headersRetained": False,
        "bodyRetained": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--with-metadata", required=True, type=Path)
    parser.add_argument("--without-metadata", required=True, type=Path)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--metadata-configured", choices=("true", "false"), required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = classify(
        json.loads(args.with_metadata.read_text("utf-8")),
        json.loads(args.without_metadata.read_text("utf-8")),
        source_sha=args.source_sha, configured=args.metadata_configured == "true",
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", "utf-8")
    print(
        "FIELD_BRAIN_TMDB_CONTEXT_DIFFERENTIAL provider=" + result["provider"] +
        " fixture=" + result["fixture"] +
        " with=" + str(result["withMetadataStreamCount"]) +
        " without=" + str(result["withoutMetadataStreamCount"]) +
        " causal_class=" + result["causalClass"] +
        " exact_sha=" + result["sourceNiakvioSha"] +
        " proof_authority=false"
    )


if __name__ == "__main__":
    main()
