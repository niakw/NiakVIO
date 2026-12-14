#!/usr/bin/env python3
"""Source-qualified ProviderBase native candidate feedback; never a Brain LLM repair.

Only exact candidate/baseline digests already reproducibly retested on source
may be joined to official Android TV candidate staging and runtime markers.
The result is a sanitized *diagnostic* history, not decoded-work identity or
publication. Log text, URLs, headers and stream digests are never persisted.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
from pathlib import Path
from typing import Any

SHA40 = re.compile(r"[a-f0-9]{40}\Z")
SHA64 = re.compile(r"[a-f0-9]{64}\Z")
PROVIDER = re.compile(r"[a-z][a-z0-9-]{1,79}\Z")
FIXTURE = re.compile(r"[a-z0-9][a-z0-9-]{0,95}\Z")
RUN = re.compile(r"[0-9]{8,20}\Z")
AUTHORITY = "native-providerbase-qualified-candidate-diagnostic-only"
BLOCKING = {
    "node_native_stream_hash_unmatched", "stream_identity_unverified",
    "official_player_unverified", "terminal_transport_unverified",
    "native_stream_not_observed", "none", "official_player_timeout",
    "conflicting_evidence",
}


def obj(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("untrusted JSON envelope")
    return value


def valid_sha(v: Any, pattern: re.Pattern) -> bool:
    return type(v) is str and bool(pattern.fullmatch(v))


def validate_qualification(proof: dict, qualification: dict, source_sha: str) -> dict:
    """Validate ONE previously qualified deterministic candidate, no LLM attribution."""
    if not valid_sha(source_sha, SHA40) or not isinstance(proof, dict):
        raise ValueError("invalid native source scope")
    provider = proof.get("provider")
    candidate = proof.get("candidateJsSha256")
    baseline = proof.get("publishedBaselineJsSha256")
    if (proof.get("schemaVersion") != 1
        or not valid_sha(provider, PROVIDER)
        or not valid_sha(candidate, SHA64)
        or not valid_sha(baseline, SHA64)
        or candidate == baseline
        or proof.get("sourceNiakvioSha") != source_sha
        or proof.get("generatedByBrain") is not False
        or proof.get("generatedByProviderBase") is not True
        or proof.get("candidateByteChanged") is not True
        or proof.get("officialTvTestAssetByteMatched") is not True
        or proof.get("publicationAllowed") is not False
        or proof.get("productionPlaybackVerified") is not False
        or proof.get("candidateSourceFamily") not in ("", None)
        or proof.get("candidateSourceFixture") not in ("", None)
        or proof.get("candidateSourceEvidence") not in ("", None)
        or proof.get("candidateSourceSha256") not in ("", None)
        or proof.get("familyPriorRevalidationRequired") is not False
        or proof.get("requiredCoreMarker") not in ("", None)
        or proof.get("brainExperimentFingerprint") not in ("", None)
        or proof.get("brainExperimentType") not in ("", None)):
        raise ValueError("native ProviderBase candidate provenance is not source-only")
    if (not isinstance(qualification, dict)
        or qualification.get("schemaVersion") != 1
        or qualification.get("authority") != "source-retest-only"
        or any(qualification.get(key) is not False for key in
               ("nativePlaybackAuthority", "providerMutationAuthority", "publicationAuthority"))
        or not isinstance(qualification.get("rows"), list)
        or type(qualification.get("rowCount")) is not int
        or qualification["rowCount"] != len(qualification["rows"])
        or len(qualification["rows"]) > 256):
        raise ValueError("untrusted ProviderBase qualification registry")
    rows = [row for row in qualification["rows"] if
            isinstance(row, dict) and row.get("providerId") == provider]
    if len(rows) != 1:
        raise ValueError("missing unique current provider qualification")
    row = rows[0]
    if (row.get("candidateJsSha256") != candidate
        or row.get("publishedBaselineSha256") != baseline
        or row.get("sourceRetestStatus") != "FULL OK"
        or row.get("qualification") != "source-remat-retest-identity-only"
        or row.get("generatedByBrainProgram") is not False
        or row.get("generatedByProviderBase") is not True
        or row.get("officialNativeExecutionProven") is not False
        or any(row.get(key) is not False for key in
               ("nativePlaybackAuthority", "providerMutationAuthority", "publicationAuthority"))
        or not valid_sha(row.get("sourceNiakvioSha"), SHA40)
        or not valid_sha(row.get("sourceCensusSha"), SHA40)
        or not valid_sha(row.get("sourceCensusRunId"), RUN)
        or not valid_sha(row.get("sourceRunId"), RUN)):
        raise ValueError("qualified source candidate digest/authority mismatch")
    # Proof is of the candidate's *bytes*, not a claim that the source-run
    # commit matches the later native-run commit (the latter can differ).
    return row


def evidence(artifacts: Path, qualification: dict, source_sha: str, run_id: str) -> dict:
    if not valid_sha(run_id, RUN):
        raise ValueError("invalid native run id")
    proofs = list(artifacts.rglob("native-candidate-remat-proof.json"))
    if len(proofs) != 1:
        raise ValueError("one candidate rematerialization proof required")
    proof = obj(proofs[0])
    qualified = validate_qualification(proof, qualification, source_sha)
    logpaths = sorted(artifacts.rglob("tv-native-corpus-*.log"))
    # Candidate target is single TV fixture. Reject mixed/duplicated logs.
    if len(logpaths) != 1 or logpaths[0].stat().st_size > 16_000_000:
        raise ValueError("exact one bounded native fixture log required")
    name = logpaths[0].name
    fixture = name.removeprefix("tv-native-corpus-").removesuffix(".log")
    if not valid_sha(fixture, FIXTURE):
        raise ValueError("invalid native candidate fixture")
    # For generic ProviderBase, proof.nativeTargetFixture is currently blank.
    # Work identity must instead be grounded in the actual official log.
    if proof.get("nativeTargetFixture") not in ("", None, fixture):
        raise ValueError("conflicting candidate work fixture")
    native_log = logpaths[0].read_text(encoding="utf-8", errors="replace")
    if len(native_log) > 16_000_000:
        raise ValueError("unbounded native evidence")
    provider = proof["provider"]
    provider64 = base64.b64encode(provider.encode()).decode().rstrip("=")
    candidate = proof["candidateJsSha256"]
    baseline = proof["publishedBaselineJsSha256"]
    loaded = False
    checked = False
    restored = False
    candidate_count: set[int] = set()
    observed_count: set[int] = set()
    ready = False
    identity_state: set[str] = set()
    for line in native_log.splitlines():
        # Restrict to canonical structured markers; never retain raw line text.
        if len(line) > 6000:
            continue
        if ("FIELD_NATIVE_PROVIDER_LOAD_RESULT client=tv fixture=" + fixture) in line:
            if ("provider64=" + provider64 + " ") in line and (
                "code_sha256=" + baseline + " ") in line:
                loaded = True
        if "FIELD_NATIVE_CANDIDATE_RUNTIME_BYTE_CHECK client=tv " in line:
            if (("provider64=" + provider64 + " ") in line
                and ("sha256=" + candidate + " matched=true runtime=official_plugin_manager") in line
                and "production_playback_authority=false" in line):
                checked = True
        if "FIELD_NATIVE_CANDIDATE_RUNTIME_RESULT client=tv " in line:
            if (("provider64=" + provider64 + " ") in line
                and ("sha256=" + candidate + " ") in line
                and "runtime=official_plugin_manager" in line
                and "authority=diagnostic_only" in line):
                result = re.search(r"\bcount=(0|[1-9][0-9]?)\b", line)
                if result:
                    candidate_count.add(int(result.group(1)))
        if "FIELD_NATIVE_CANDIDATE_RESTORED client=tv " in line:
            if (("provider64=" + provider64 + " ") in line
                and "exact_previous_state=true" in line
                and "diagnostic_only=true" in line):
                restored = True
        if ("FIELD_NATIVE_RESULT client=tv fixture=" + fixture) in line:
            if ("provider64=" + provider64 + " ") in line:
                result = re.search(r"\bcount=(0|[1-9][0-9]?)\b", line)
                if result:
                    observed_count.add(int(result.group(1)))
        if ("FIELD_NATIVE_PLAYER client=tv fixture=" + fixture) in line:
            if (("provider64=" + provider64 + " ") in line
                and "state=ready " in line and "engine=nuvio-tv-production " in line
                and "production_surface=true" in line
                and "diagnostic_played=true" in line):
                w = re.search(r"\bvideo_width=([0-9]{1,5})\b", line)
                h = re.search(r"\bvideo_height=([0-9]{1,5})\b", line)
                ready = bool(w and h and 0 < int(w.group(1)) <= 8192
                             and 0 < int(h.group(1)) <= 8192)
        if ("FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN provider=" + provider +
            " fixture=" + fixture + " client=tv ") in line:
            reason = re.search(r"\bblocking_stage=([a-z0-9_]+)\b", line)
            if reason:
                if reason.group(1) not in BLOCKING:
                    raise ValueError("unrecognized native identity gate reason")
                identity_state.add(reason.group(1))
    if len(candidate_count) > 1 or len(observed_count) > 1 or len(identity_state) > 1:
        raise ValueError("conflicting native candidate runtime evidence")
    reported = next(iter(candidate_count)) if candidate_count else None
    observed = next(iter(observed_count)) if observed_count else None
    # All actual executions must preserve source candidate bytes and publish
    # no side effect. Zero streams remain a valid *negative* learning row.
    strict = loaded and checked and restored and reported is not None
    if strict and reported != observed:
        raise ValueError("candidate/native source count disagrees")
    identity = next(iter(identity_state)) if identity_state else "not_observed"
    return {
        "nativeRunId": run_id, "sourceNiakvioSha": source_sha,
        "provider": provider, "nativeFixture": fixture,
        "sourceQualificationRunId": qualified["sourceRunId"],
        "sourceQualificationSha": qualified["sourceNiakvioSha"],
        "candidateJsSha256": candidate, "publishedBaselineJsSha256": baseline,
        "generatedByBrainProgram": False, "generatedByProviderBase": True,
        "officialLoadedBaseline": loaded, "candidateRuntimeByteMatched": checked,
        "candidateRuntimeRestored": restored, "candidateReportedStreamCount": reported,
        "nativeObservedStreamCount": observed,
        "officialPlayerReadyObserved": ready,
        "nativeIdentityBlockingStage": identity,
        "candidateExecutionAttested": strict,
        "nativeDecodedVideoCertified": False,
        "nativeWorkIdentityCertified": False,
        "functionalRepairCertified": False,
        "publicationAllowed": False,
        "status": "source-qualified-native-candidate-diagnostic",
    }


def persist(artifacts: Path, ledger: Path, qualification: dict,
            source_sha: str, run_id: str) -> dict:
    item = evidence(artifacts, qualification, source_sha, run_id)
    if ledger.exists():
        state = obj(ledger)
        if (state.get("schemaVersion") != 1
            or state.get("authority") != AUTHORITY
            or any(state.get(f) is not False for f in
                   ("publicationAuthority", "nativePlaybackAuthority",
                    "providerMutationAuthority"))
            or not isinstance(state.get("rows"), list)):
            raise ValueError("untrusted native ProviderBase candidate history")
    else:
        state = {
            "schemaVersion": 1, "authority": AUTHORITY,
            "publicationAuthority": False, "nativePlaybackAuthority": False,
            "providerMutationAuthority": False, "rows": [],
        }
    matches = [r for r in state["rows"] if
               isinstance(r, dict) and r.get("nativeRunId") == run_id]
    if matches:
        if len(matches) != 1 or matches[0] != item:
            raise ValueError("conflicting duplicate official native candidate")
        return item
    state["rows"].append(item)
    state["rows"].sort(key=lambda row: (str(row.get("nativeRunId")),
                                        str(row.get("provider"))))
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print("FIELD_NATIVE_PROVIDERBASE_DIAGNOSTIC persisted=true provider=" +
          item["provider"] + " runtime_attested=" +
          str(item["candidateExecutionAttested"]).lower() +
          " streams=" + str(item["candidateReportedStreamCount"]) +
          " ready=" + str(item["officialPlayerReadyObserved"]).lower() +
          " identity_join=" + item["nativeIdentityBlockingStage"] +
          " native_certified=false publication=false")
    return item


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifacts", type=Path, required=True)
    p.add_argument("--qualification", type=Path, required=True)
    p.add_argument("--ledger", type=Path, required=True)
    p.add_argument("--source-sha", required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--classify-only", action="store_true")
    args = p.parse_args()
    qualification = obj(args.qualification)
    if args.classify_only:
        proofs = list(args.artifacts.rglob("native-candidate-remat-proof.json"))
        if len(proofs) != 1:
            raise ValueError("one staging proof expected")
        proof = obj(proofs[0])
        row = validate_qualification(proof, qualification, args.source_sha)
        print("FIELD_NATIVE_PROVIDERBASE_CLASSIFIED provider=" + row["providerId"] +
              " kind=source_owned_providerbase brain_mutation=false native=false")
    else:
        persist(args.artifacts, args.ledger, qualification,
                args.source_sha, args.run_id)


if __name__ == "__main__":
    main()
