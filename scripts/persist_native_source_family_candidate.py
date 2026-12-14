#!/usr/bin/env python3
"""Persist sanitized, non-authoritative official TV source-family candidate evidence.

This is NOT a Brain-generated Core experiment and cannot certify playback.
Never persist log lines, media URLs, cookies, headers, or signed HLS tokens.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

SHA40 = re.compile(r"[a-f0-9]{40}")
SHA64 = re.compile(r"[a-f0-9]{64}")
RUN = re.compile(r"[0-9]{8,20}")
PROVIDER = re.compile(r"[a-z][a-z0-9-]{1,79}")
FIXTURE = re.compile(r"[a-z0-9][a-z0-9-]{0,95}")
AUTHORITY = "native-source-family-candidate-diagnostic-only"
FAMILY = "catalogue-json-anime-seasons-v1"
MARKER = "NIAKVIO_CATALOGUE_JSON_SEASONS_SOURCE_FAMILY_V1"


def load(path: Path) -> dict:
    obj = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(obj, dict):
        raise ValueError("JSON authority must be an object")
    return obj


def exact_str(proof: dict, key: str, pattern: re.Pattern) -> str:
    value = str(proof.get(key) or "")
    if not pattern.fullmatch(value):
        raise ValueError("invalid " + key)
    return value


def diagnostic(artifact_root: Path, source_sha: str, run_id: str) -> dict:
    if not SHA40.fullmatch(source_sha) or not RUN.fullmatch(run_id):
        raise ValueError("source SHA and run ID must be exact")
    proofs = sorted(artifact_root.rglob("native-candidate-remat-proof.json"))
    if len(proofs) != 1:
        raise ValueError("expected exactly one native family candidate proof")
    proof = load(proofs[0])
    provider = exact_str(proof, "provider", PROVIDER)
    fixture = exact_str(proof, "nativeTargetFixture", FIXTURE)
    prior_fixture = exact_str(proof, "candidateSourceFixture", FIXTURE)
    upstream_sha = exact_str(proof, "candidateSourceSha256", SHA64)
    candidate_sha = exact_str(proof, "candidateJsSha256", SHA64)
    baseline_sha = exact_str(proof, "publishedBaselineJsSha256", SHA64)
    if (
        proof.get("sourceNiakvioSha") != source_sha
        or proof.get("generatedByBrain") is not False
        or proof.get("generatedByProviderBase") is not True
        or proof.get("candidateByteChanged") is not True
        or proof.get("officialTvTestAssetByteMatched") is not True
        or proof.get("productionPlaybackVerified") is not False
        or proof.get("publicationAllowed") is not False
        or proof.get("familyPriorRevalidationRequired") is not True
        or proof.get("candidateSourceFamily") != FAMILY
        or proof.get("candidateSourceEvidence") != "persisted-exact-source-route-proof-lkg"
        or proof.get("requiredCoreMarker") != MARKER
        or proof.get("brainExperimentFingerprint")
        or proof.get("brainExperimentType")
        or candidate_sha == baseline_sha
    ):
        raise ValueError("source-owned family provenance/authority mismatch")

    # The source record omits the native corpus's release year, but every
    # requested work/season/episode token must still be identical.
    def normalized(slug: str) -> str:
        return re.sub(r"-(?:19|20)[0-9]{2}-(s[0-9]{1,3}e[0-9]{1,3})$", r"-\1", slug)
    if normalized(fixture) != normalized(prior_fixture):
        raise ValueError("native/source work or episode mismatch")

    logpaths = sorted(artifact_root.rglob("tv-native-corpus-*.log"))
    checks = {"runtimeByteMatched": False, "runtimeResultObserved": False,
              "runtimeRestoredObserved": False}
    native_counts: set[int] = set()
    for path in logpaths[:16]:
        if not path.is_file() or path.stat().st_size > 16_000_000:
            continue
        data = path.read_text(encoding="utf-8", errors="replace")
        for line in data.splitlines():
            if "FIELD_NATIVE_CANDIDATE_RUNTIME_BYTE_CHECK client=tv" in line:
                if ("sha256=" + candidate_sha + " matched=true runtime=official_plugin_manager") in line:
                    checks["runtimeByteMatched"] = True
            if "FIELD_NATIVE_CANDIDATE_RUNTIME_RESULT client=tv" in line:
                if ("sha256=" + candidate_sha + " ") not in line or "authority=diagnostic_only" not in line:
                    continue
                count_match = re.search(r"\\bcount=(0|[1-9][0-9]?)\\b", line)
                if count_match:
                    native_counts.add(int(count_match.group(1)))
                    checks["runtimeResultObserved"] = True
            if "FIELD_NATIVE_CANDIDATE_RESTORED client=tv" in line:
                checks["runtimeRestoredObserved"] = True
    if len(native_counts) > 1:
        raise ValueError("conflicting native candidate runtime result counts")
    reported = next(iter(native_counts)) if native_counts else None
    # These are diagnostic source-stage facts, not decoding/identity proof:
    # downstream media-identity and frame gates remain independent.
    return {
        "nativeRunId": run_id, "sourceNiakvioSha": source_sha,
        "provider": provider, "nativeFixture": fixture,
        "sourceFixture": prior_fixture, "sourceFamily": FAMILY,
        "upstreamSourceSha256": upstream_sha,
        "publishedBaselineJsSha256": baseline_sha,
        "candidateJsSha256": candidate_sha,
        "officialTvTestAssetByteMatched": True,
        **checks,
        "candidateRawStreamCount": reported,
        "candidateExtractionState": (
            "native_zero_stream" if reported == 0 else
            "native_stream_rows_unverified" if reported is not None else "not_observed"
        ),
        "nativeDecodedVideoCertified": False,
        "nativeIdentityCertified": False,
        "functionalRepairCertified": False,
        "publicationAllowed": False,
        "status": ("source-owned-candidate-runtime-attested"
                   if all(checks.values()) else "source-owned-candidate-runtime-unproven"),
    }


def persist(artifact_root: Path, ledger: Path, source_sha: str, run_id: str) -> dict:
    row = diagnostic(artifact_root, source_sha, run_id)
    if ledger.exists():
        state = load(ledger)
        if (state.get("schemaVersion") != 1
            or state.get("authority") != AUTHORITY
            or state.get("publicationAuthority") is not False
            or state.get("nativePlaybackAuthority") is not False
            or state.get("providerMutationAuthority") is not False
            or not isinstance(state.get("rows"), list)):
            raise ValueError("untrusted source-family diagnostic ledger")
    else:
        state = {
            "schemaVersion": 1, "authority": AUTHORITY,
            "publicationAuthority": False, "nativePlaybackAuthority": False,
            "providerMutationAuthority": False, "rows": [],
        }
    previous = [
        item for item in state["rows"] if
        isinstance(item, dict)
        and item.get("nativeRunId") == run_id
        and item.get("provider") == row["provider"]
        and item.get("nativeFixture") == row["nativeFixture"]
    ]
    if previous:
        if len(previous) != 1 or previous[0] != row:
            raise ValueError("conflicting duplicate native family candidate evidence")
        return row
    state["rows"].append(row)
    state["rows"].sort(key=lambda x: (str(x.get("nativeRunId")), str(x.get("provider")),
                                        str(x.get("nativeFixture"))))
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print("FIELD_NATIVE_SOURCE_FAMILY_DIAGNOSTIC persisted=true provider=" +
          row["provider"] + " runtime_attested=" +
          str(row["status"] == "source-owned-candidate-runtime-attested").lower() +
          " native_decoded=false publication=false")
    return row


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifacts", type=Path, required=True)
    p.add_argument("--ledger", type=Path, required=True)
    p.add_argument("--source-sha", required=True)
    p.add_argument("--run-id", required=True)
    args = p.parse_args()
    persist(args.artifacts, args.ledger, args.source_sha, args.run_id)


if __name__ == "__main__":
    main()
