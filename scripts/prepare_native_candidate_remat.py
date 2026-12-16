#!/usr/bin/env python3
"""Source-pinned ephemeral ProviderBase candidate; never a published/Brain repair."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARKER = "NIAKVIO_PROVIDER_NATIVE_PLAYER_HEDGE_V27"
ANIME_JSON_FAMILY_MARKER = "NIAKVIO_CATALOGUE_JSON_SEASONS_SOURCE_FAMILY_V1"
# Family oracle only, not a Brain-generated production repair. These source-
# positive fixtures are already attested by official TV runs. New source-owned
# metadata generator bytes must be rematerialized and tested in ISOLATION,
# without making those source positives into identity or publication proof.
SOURCE_EPISODE_ORACLES = {
    "NIAKVIO_NEKO_SOURCE_EPLISTER_COORDINATE_V4": (
        "neko-sama", "dr-stone-2019-s01e01",
    ),
    "NIAKVIO_KURAGE_SOURCE_COORDINATE_V2": (
        "kurage", "black-clover-2017-s01e01",
    ),
}
def validate_source_episode_oracle_scope(
    marker: str, provider: str, fixture: str, current_source: str,
) -> None:
    if marker not in SOURCE_EPISODE_ORACLES:
        return
    if (provider, fixture) != SOURCE_EPISODE_ORACLES[marker]:
        raise ValueError("source-episode oracle must use attested exact provider/fixture")
    if marker in current_source:
        raise ValueError("source-episode oracle already present in published parent")

# Additional causal signatures are source-owned bounded family or Core/ProviderBase
# mechanisms. The caller cannot substitute provider-specific executable code.
REQUIRED_MARKERS = {
    "",
    "NIAKVIO_HLS_TS_WRAPPED_AAC_RENDITION_V20",
    "NIAKVIO_PROVIDER_NATIVE_FETCH_CAPABILITY_GATE_V28",
    "NIAKVIO_PROVIDER_NATIVE_BLOCKING_ORIGIN_PRIORITY_EXPERIMENT_V29",
    "NIAKVIO_PROVIDER_NATIVE_HLS_ROOT_RECEIPT_V30",
    "NIAKVIO_PROVIDER_NATIVE_HLS_RECEIPT_DEDUPE_V31",
    ANIME_JSON_FAMILY_MARKER,
    *SOURCE_EPISODE_ORACLES.keys(),
}


BRAIN_EXPERIMENT_TYPE = "native-blocking-player-origin-priority"
BRAIN_RUNTIME_SCOPE = "native-blocking-fetch"
BRAIN_MARKER = "NIAKVIO_PROVIDER_NATIVE_BLOCKING_ORIGIN_PRIORITY_EXPERIMENT_V29"
BRAIN_LEDGER = ROOT / "automation" / "brain-native-candidate-experiments.json"
NATIVE_FAMILY_HISTORY = ROOT / "automation" / "native-source-family-candidate-history.json"


def exact_source_family_zero_witness(
    provider: str,
    fixture: str,
    candidate_sha: str,
    upstream_sha: str,
    *,
    ledger_path: Path | None = None,
) -> str:
    """Return a prior official-TV zero-stream run for *identical* candidate bytes.

    Historic source-route positives cannot override an already executed and
    restored zero-stream candidate. New executable bytes, upstream source
    provenance or a genuinely different fixture remain eligible. The ledger
    has no power to declare provider repairs, only suppress exact repeats.
    """
    ledger_file = ledger_path or NATIVE_FAMILY_HISTORY
    if not ledger_file.is_file():
        return ""
    data = json.loads(ledger_file.read_text(encoding="utf-8"))
    if (
        not isinstance(data, dict)
        or data.get("schemaVersion") != 1
        or data.get("authority") != "native-source-family-candidate-diagnostic-only"
        or any(data.get(key) is not False for key in (
            "publicationAuthority", "nativePlaybackAuthority",
            "providerMutationAuthority",
        ))
        or not isinstance(data.get("rows"), list)
    ):
        raise ValueError("untrusted native family diagnostic history")
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,79}", provider):
        raise ValueError("invalid native family provider identity")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,95}", fixture):
        raise ValueError("invalid native family fixture identity")
    if not re.fullmatch(r"[0-9a-f]{64}", candidate_sha) or not re.fullmatch(
        r"[0-9a-f]{64}", upstream_sha
    ):
        raise ValueError("native family digest must be exact")
    witnesses = []
    for row in data["rows"]:
        if not isinstance(row, dict):
            continue
        if any(row.get(k) != v for k, v in (
            ("provider", provider), ("nativeFixture", fixture),
            ("candidateJsSha256", candidate_sha),
            ("upstreamSourceSha256", upstream_sha),
            ("sourceFamily", "catalogue-json-anime-seasons-v1"),
            ("status", "source-owned-candidate-runtime-attested"),
            ("candidateExtractionState", "native_zero_stream"),
        )):
            continue
        if type(row.get("candidateRawStreamCount")) is not int or row["candidateRawStreamCount"] != 0:
            continue
        if any(row.get(key) is not True for key in (
            "officialTvTestAssetByteMatched", "runtimeByteMatched",
            "runtimeResultObserved", "runtimeRestoredObserved",
        )):
            continue
        if any(row.get(key) is not False for key in (
            "nativeDecodedVideoCertified", "nativeIdentityCertified",
            "functionalRepairCertified", "publicationAllowed",
        )):
            continue
        run = str(row.get("nativeRunId") or "")
        if re.fullmatch(r"[0-9]{8,20}", run):
            witnesses.append(run)
    return sorted(witnesses)[-1] if witnesses else ""


HOST = re.compile(r"(?=.{1,253}$)[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?")
SHA40 = re.compile(r"[a-f0-9]{40}")
SHA64 = re.compile(r"[a-f0-9]{64}")


def _validate_brain_experiment(raw: str, provider: str, source_sha: str | None = None) -> dict:
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Brain candidate experiment must be an object")
    if value.get("experimentType") != BRAIN_EXPERIMENT_TYPE:
        raise ValueError("unsupported Brain candidate experiment")
    if str(value.get("providerId") or "").strip().lower() != provider:
        raise ValueError("Brain candidate provider mismatch")
    if value.get("runtimeScope") != BRAIN_RUNTIME_SCOPE:
        raise ValueError("Brain candidate runtime scope mismatch")
    if value.get("candidateOnly") is not True or value.get("generatedByBrain") is not True:
        raise ValueError("Brain candidate provenance missing")
    if any(value.get(flag) is not False for flag in (
        "proofAuthority", "publicationAuthority", "nativePlaybackAuthority",
        "providerMutationAuthority",
    )):
        raise ValueError("Brain candidate cannot carry authority")
    evidence_sha = str(value.get("sourceNiakvioSha") or "").strip().lower()
    artifact_sha = str(value.get("providerArtifactSha256") or "").strip().lower()
    run_id = str(value.get("sourceRunId") or "").strip()
    client_sha = str(value.get("officialClientSha") or "").strip().lower()
    if not SHA40.fullmatch(evidence_sha):
        raise ValueError("Brain candidate source NiakVIO SHA invalid")
    if source_sha is not None and evidence_sha != source_sha:
        raise ValueError("explicit Brain candidate must target the exact observed NiakVIO SHA")
    if not SHA64.fullmatch(artifact_sha) or not run_id.isdigit():
        raise ValueError("Brain candidate source provenance invalid")
    if client_sha and not SHA40.fullmatch(client_sha):
        raise ValueError("Brain candidate official client SHA invalid")
    def hosts(key: str) -> list[str]:
        out = []
        for item in value.get(key) or []:
            host = str(item or "").strip().lower().rstrip(".")
            if HOST.fullmatch(host) and host not in out:
                out.append(host)
            if len(out) >= 4:
                break
        return out
    preferred = hosts("preferredHosts")
    deprioritized = [host for host in hosts("deprioritizedHosts") if host not in preferred]
    if not preferred or not deprioritized:
        raise ValueError("Brain candidate requires preferred and deprioritized origins")
    fingerprint = str(value.get("experimentFingerprint") or "").strip().lower()
    basis_keys = (
        "experimentType", "providerId", "fixture", "requestType",
        "sourceNiakvioSha", "sourceRunId", "providerArtifactSha256",
        "officialClientSha", "runtimeScope", "preferredHosts",
        "deprioritizedHosts", "evidencePattern",
    )
    basis = {key: value.get(key) for key in basis_keys}
    expected = hashlib.sha256(
        json.dumps(basis, sort_keys=True, separators=(",", ":")).encode("ascii")
    ).hexdigest()
    if not SHA64.fullmatch(fingerprint) or fingerprint != expected:
        raise ValueError("Brain candidate fingerprint mismatch")
    brain_sha = str(value.get("brainSha") or "").strip().lower()
    if brain_sha and not SHA40.fullmatch(brain_sha):
        raise ValueError("Brain candidate Brain SHA invalid")
    return {
        **{key: value.get(key) for key in basis_keys},
        "brainSha": brain_sha,
        "preferredHosts": preferred,
        "deprioritizedHosts": deprioritized,
        "experimentFingerprint": fingerprint,
        "candidateOnly": True,
        "generatedByBrain": True,
        "proofAuthority": False,
        "publicationAuthority": False,
        "nativePlaybackAuthority": False,
        "providerMutationAuthority": False,
    }




V30_MARKER = "NIAKVIO_PROVIDER_NATIVE_HLS_ROOT_RECEIPT_V30"
V30_EXPERIMENT_TYPE = "native-hls-master-receipt-v30"
V30_EVIDENCE_PATTERN = "same-hls-root-2xx-then-403-pre-player"
V30_FINGERPRINT_KEYS = (
    "experimentType", "providerId", "fixture", "requestType",
    "sourceNiakvioSha", "sourceRunId", "providerArtifactSha256",
    "officialClientSha", "runtimeScope", "evidencePattern",
    "priorCandidateRunId", "priorCandidateSourceSha",
    "priorCandidateJsSha256",
)


def _validate_brain_hls_receipt_experiment(raw: str, provider: str, baseline_sha: str) -> dict:
    """Reject V30 if the original exact source and restored V29 failure are not persisted."""
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Brain V30 must be an object")
    permitted = set(V30_FINGERPRINT_KEYS) | {
        "schemaVersion", "experimentFingerprint", "candidateOnly", "generatedByBrain",
        "modelExecuted", "proofAuthority", "publicationAuthority",
        "nativePlaybackAuthority", "providerMutationAuthority", "brainSha",
    }
    if set(value) - permitted:
        raise ValueError("Brain V30 contains unknown/private fields")
    if (
        value.get("schemaVersion") != 1
        or value.get("experimentType") != V30_EXPERIMENT_TYPE
        or value.get("evidencePattern") != V30_EVIDENCE_PATTERN
        or value.get("runtimeScope") != BRAIN_RUNTIME_SCOPE
        or value.get("providerId") != provider
        or value.get("providerArtifactSha256") != baseline_sha
        or value.get("candidateOnly") is not True
        or value.get("generatedByBrain") is not True
        or value.get("modelExecuted") is not False
        or any(value.get(flag) is not False for flag in (
            "proofAuthority", "publicationAuthority", "nativePlaybackAuthority",
            "providerMutationAuthority",
        ))
    ):
        raise ValueError("Brain V30 provenance or authority mismatch")
    for field in ("sourceNiakvioSha", "officialClientSha", "priorCandidateSourceSha"):
        if not SHA40.fullmatch(str(value.get(field) or "")):
            raise ValueError("Brain V30 source/client SHA invalid")
    for field in ("providerArtifactSha256", "priorCandidateJsSha256"):
        if not SHA64.fullmatch(str(value.get(field) or "")):
            raise ValueError("Brain V30 bundle SHA invalid")
    for field in ("sourceRunId", "priorCandidateRunId"):
        if not re.fullmatch(r"[0-9]{8,20}", str(value.get(field) or "")):
            raise ValueError("Brain V30 run ID invalid")
    fingerprint = str(value.get("experimentFingerprint") or "")
    expected = hashlib.sha256(json.dumps(
        {key: value.get(key) for key in V30_FINGERPRINT_KEYS},
        sort_keys=True, separators=(",", ":"),
    ).encode("ascii")).hexdigest()
    if fingerprint != expected:
        raise ValueError("Brain V30 fingerprint invalid")
    brain_sha = str(value.get("brainSha") or "")
    if brain_sha and not SHA40.fullmatch(brain_sha):
        raise ValueError("Brain V30 Brain SHA invalid")

    ledger = json.loads(BRAIN_LEDGER.read_text(encoding="utf-8"))
    if (
        ledger.get("authority") != "candidate-only"
        or ledger.get("publicationAuthority") is not False
        or ledger.get("providerMutationAuthority") is not False
    ):
        raise ValueError("Brain V30 native candidate ledger untrusted")
    witnesses = []
    for row in ledger.get("rows") or []:
        if not isinstance(row, dict):
            continue
        if any(str(row.get(k) or "") != str(value.get(k) or "") for k in (
            "providerId", "sourceNiakvioSha", "sourceRunId",
            "providerArtifactSha256", "officialClientSha",
        )):
            continue
        if any(row.get(flag) is not False for flag in (
            "proofAuthority", "publicationAuthority",
            "nativePlaybackAuthority", "providerMutationAuthority",
        )):
            continue
        matches = [
            attempt for attempt in (row.get("candidateAttempts") or [])
            if isinstance(attempt, dict)
            and attempt.get("candidateVerdict") == "candidate_zero_stream"
            and attempt.get("candidateExecutionObserved") is True
            and attempt.get("candidateRestoredObserved") is True
            and attempt.get("candidateDecodedVideoObserved") is False
            and str(attempt.get("candidateRunId") or "") == str(value.get("priorCandidateRunId"))
            and attempt.get("candidateSourceSha") == value.get("priorCandidateSourceSha")
            and attempt.get("candidateJsSha256") == value.get("priorCandidateJsSha256")
            and attempt.get("validatedRepair") is False
            and attempt.get("publicationAllowed") is False
        ]
        if len(matches) == 1:
            witnesses.append(row)
    if len(witnesses) != 1:
        raise ValueError("Brain V30 lacks unique executed/restored V29 negative witness")
    return {**{key: value.get(key) for key in V30_FINGERPRINT_KEYS},
            "schemaVersion": 1, "experimentFingerprint": expected,
            "brainSha": brain_sha, "candidateOnly": True,
            "generatedByBrain": True, "modelExecuted": False,
            "proofAuthority": False, "publicationAuthority": False,
            "nativePlaybackAuthority": False, "providerMutationAuthority": False}


def _select_persisted_brain_hls_receipt_experiment(provider: str, baseline_sha: str) -> dict:
    """Recompile only an immutable Brain V30 plan already persisted in Learning."""
    ledger = json.loads(BRAIN_LEDGER.read_text(encoding="utf-8"))
    plans = []
    for row in ledger.get("rows") or []:
        if not isinstance(row, dict) or row.get("providerId") != provider:
            continue
        for plan in row.get("candidateFollowUpExperiments") or []:
            if not isinstance(plan, dict):
                continue
            try:
                validated = _validate_brain_hls_receipt_experiment(
                    json.dumps(plan, sort_keys=True), provider, baseline_sha,
                )
            except (ValueError, KeyError, TypeError, json.JSONDecodeError):
                continue
            if not SHA40.fullmatch(str(validated.get("brainSha") or "")):
                continue
            plans.append(validated)
    if len(plans) != 1:
        raise ValueError("Brain V30 requires one exact persisted HLS receipt experiment")
    return plans[0]


V31_MARKER = "NIAKVIO_PROVIDER_NATIVE_HLS_RECEIPT_DEDUPE_V31"
V31_EXPERIMENT_TYPE = "native-hls-master-receipt-dedupe-v31"
V31_EVIDENCE_PATTERN = "v30-zero-after-same-hls-root-2xx-403-first-wins-dedupe"
V31_TRANSFER_KIND = "same-provider-current-parent-v31-positive"
V31_TRANSFER_EVIDENCE_PATTERN = "prior-v31-terminal-decode-current-parent-structural-replay"
V31_FINGERPRINT_KEYS = (
    "experimentType", "providerId", "fixture", "requestType",
    "sourceNiakvioSha", "sourceRunId", "providerArtifactSha256",
    "officialClientSha", "runtimeScope", "evidencePattern",
    "parentExperimentFingerprint", "priorCandidateRunId",
    "priorCandidateSourceSha", "priorCandidateJsSha256",
)
V31_TRANSFER_FINGERPRINT_KEYS = (
    "experimentType", "providerId", "fixture", "requestType",
    "sourceNiakvioSha", "providerArtifactSha256", "runtimeScope",
    "evidencePattern", "transferKind",
    "transferSourceExperimentFingerprint", "transferSourceCandidateRunId",
    "transferSourceCandidateSourceSha", "transferSourceCandidateJsSha256",
)


def _v31_positive_attempt(plan: dict, attempt: dict) -> bool:
    return bool(
        plan.get("experimentType") == V31_EXPERIMENT_TYPE
        and plan.get("candidateOnly") is True
        and plan.get("generatedByBrain") is True
        and all(plan.get(flag) is False for flag in (
            "proofAuthority", "publicationAuthority",
            "nativePlaybackAuthority", "providerMutationAuthority",
        ))
        and isinstance(attempt, dict)
        and attempt.get("candidateExperimentType") == V31_EXPERIMENT_TYPE
        and attempt.get("candidateExecutionObserved") is True
        and attempt.get("candidateRestoredObserved") is True
        and attempt.get("candidateExtractionNonEmpty") is True
        and attempt.get("candidateTerminalReaderHealthy") is True
        and attempt.get("candidateDecodedVideoObserved") is True
        and attempt.get("candidateVerdict") == "candidate_terminal_decode_observed"
        and attempt.get("validatedRepair") is False
        and attempt.get("publicationAllowed") is False
    )


def _v31_transfer_structure_compatible(source: str) -> bool:
    """Current parent must still expose the exact generic failure shape."""
    if V31_MARKER in source or "__nuvioCoreMediaProofV1" not in source:
        return False
    first_wins = re.compile(
        r"function\s+_dedupeStreamRows\(rows\)\s*\{"
        r"[\s\S]{0,900}?const\s+seen\s*=\s*new\s+Set\(\);"
        r"[\s\S]{0,1800}?seen\.has\(key\)[\s\S]{0,160}?continue;",
        re.M,
    )
    return first_wins.search(source) is not None


def _validate_brain_hls_dedupe_experiment(
    raw: str,
    provider: str,
    baseline_sha: str,
    *,
    target_source_sha: str = "",
) -> dict:
    """Validate exact-source V31 or a candidate-only transfer to a new parent."""
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Brain V31 object must be a JSON object")
    transfer = value.get("transferKind") == V31_TRANSFER_KIND
    common = {
        "schemaVersion", "experimentFingerprint", "candidateOnly",
        "generatedByBrain", "modelExecuted", "proofAuthority",
        "publicationAuthority", "nativePlaybackAuthority",
        "providerMutationAuthority", "brainSha",
    }
    keys = V31_TRANSFER_FINGERPRINT_KEYS if transfer else V31_FINGERPRINT_KEYS
    if set(value) - (set(keys) | common):
        raise ValueError("Brain V31 object contains unknown/private fields")
    expected_pattern = V31_TRANSFER_EVIDENCE_PATTERN if transfer else V31_EVIDENCE_PATTERN
    if (
        value.get("schemaVersion") != 1
        or value.get("experimentType") != V31_EXPERIMENT_TYPE
        or value.get("evidencePattern") != expected_pattern
        or value.get("runtimeScope") != BRAIN_RUNTIME_SCOPE
        or value.get("providerId") != provider
        or value.get("providerArtifactSha256") != baseline_sha
        or value.get("candidateOnly") is not True
        or value.get("generatedByBrain") is not True
        or value.get("modelExecuted") is not False
        or any(value.get(flag) is not False for flag in (
            "proofAuthority", "publicationAuthority", "nativePlaybackAuthority",
            "providerMutationAuthority",
        ))
    ):
        raise ValueError("Brain V31 provenance or authority mismatch")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,95}", str(value.get("fixture") or "")):
        raise ValueError("Brain V31 fixture invalid")
    if value.get("requestType") not in {"anime", "tv", "movie"}:
        raise ValueError("Brain V31 request type invalid")
    brain_sha = str(value.get("brainSha") or "")
    if brain_sha and not SHA40.fullmatch(brain_sha):
        raise ValueError("Brain V31 validated Brain SHA invalid")

    ledger = json.loads(BRAIN_LEDGER.read_text(encoding="utf-8"))
    if (
        ledger.get("authority") != "candidate-only"
        or ledger.get("publicationAuthority") is not False
        or ledger.get("providerMutationAuthority") is not False
    ):
        raise ValueError("Brain V31 ledger authority invalid")

    if transfer:
        if not SHA40.fullmatch(str(value.get("sourceNiakvioSha") or "")):
            raise ValueError("Brain V31 transfer target source SHA invalid")
        if target_source_sha and value.get("sourceNiakvioSha") != target_source_sha:
            raise ValueError("Brain V31 transfer targets a different source SHA")
        for key in (
            "providerArtifactSha256", "transferSourceExperimentFingerprint",
            "transferSourceCandidateJsSha256",
        ):
            if not SHA64.fullmatch(str(value.get(key) or "")):
                raise ValueError("Brain V31 transfer artifact/fingerprint invalid")
        if not SHA40.fullmatch(str(value.get("transferSourceCandidateSourceSha") or "")):
            raise ValueError("Brain V31 transfer source SHA invalid")
        if not re.fullmatch(r"[0-9]{8,20}", str(value.get("transferSourceCandidateRunId") or "")):
            raise ValueError("Brain V31 transfer source run invalid")
        expected = hashlib.sha256(json.dumps(
            {key: value.get(key) for key in V31_TRANSFER_FINGERPRINT_KEYS},
            sort_keys=True, separators=(",", ":"),
        ).encode("ascii")).hexdigest()
        if value.get("experimentFingerprint") != expected:
            raise ValueError("Brain V31 transfer fingerprint mismatch")
        witnesses = []
        for parent in (ledger.get("rows") or [])[:512]:
            if not isinstance(parent, dict) or parent.get("providerId") != provider:
                continue
            for plan in (parent.get("candidateFollowUpExperiments") or [])[:16]:
                if (
                    not isinstance(plan, dict)
                    or plan.get("experimentType") != V31_EXPERIMENT_TYPE
                    or plan.get("transferKind")
                    or plan.get("experimentFingerprint") != value.get("transferSourceExperimentFingerprint")
                    or plan.get("providerArtifactSha256") == baseline_sha
                ):
                    continue
                for attempt in (plan.get("candidateAttempts") or [])[-8:]:
                    if (
                        _v31_positive_attempt(plan, attempt)
                        and str(attempt.get("candidateRunId") or "") == str(value.get("transferSourceCandidateRunId"))
                        and attempt.get("candidateSourceSha") == value.get("transferSourceCandidateSourceSha")
                        and attempt.get("candidateJsSha256") == value.get("transferSourceCandidateJsSha256")
                    ):
                        witnesses.append((parent, plan, attempt))
        if len(witnesses) != 1:
            raise ValueError("Brain V31 transfer lacks one exact positive historical witness")
        return {
            **{key: value.get(key) for key in V31_TRANSFER_FINGERPRINT_KEYS},
            "schemaVersion": 1,
            "experimentFingerprint": expected,
            "brainSha": brain_sha,
            "candidateOnly": True,
            "generatedByBrain": True,
            "modelExecuted": False,
            "proofAuthority": False,
            "publicationAuthority": False,
            "nativePlaybackAuthority": False,
            "providerMutationAuthority": False,
        }

    for key in ("sourceNiakvioSha", "officialClientSha", "priorCandidateSourceSha"):
        if not SHA40.fullmatch(str(value.get(key) or "")):
            raise ValueError("Brain V31 source/client SHA invalid")
    for key in ("providerArtifactSha256", "priorCandidateJsSha256", "parentExperimentFingerprint"):
        if not SHA64.fullmatch(str(value.get(key) or "")):
            raise ValueError("Brain V31 artifact/parent fingerprint invalid")
    for key in ("sourceRunId", "priorCandidateRunId"):
        if not re.fullmatch(r"[0-9]{8,20}", str(value.get(key) or "")):
            raise ValueError("Brain V31 exact run invalid")
    expected = hashlib.sha256(json.dumps(
        {key: value.get(key) for key in V31_FINGERPRINT_KEYS},
        sort_keys=True, separators=(",", ":"),
    ).encode("ascii")).hexdigest()
    if value.get("experimentFingerprint") != expected:
        raise ValueError("Brain V31 deterministic fingerprint mismatch")
    witnesses = []
    for parent in (ledger.get("rows") or [])[:512]:
        if not isinstance(parent, dict) or any(
            str(parent.get(key) or "") != str(value.get(key) or "")
            for key in ("providerId", "providerArtifactSha256", "sourceNiakvioSha",
                        "sourceRunId", "officialClientSha", "fixture", "requestType")
        ):
            continue
        if any(parent.get(flag) is not False for flag in (
            "proofAuthority", "publicationAuthority",
            "nativePlaybackAuthority", "providerMutationAuthority",
        )):
            continue
        for follow in (parent.get("candidateFollowUpExperiments") or [])[:8]:
            if not isinstance(follow, dict) or (
                follow.get("experimentType") != "native-hls-master-receipt-v30"
                or follow.get("experimentFingerprint") != value.get("parentExperimentFingerprint")
                or follow.get("candidateOnly") is not True
                or follow.get("generatedByBrain") is not True
                or any(follow.get(flag) is not False for flag in (
                    "proofAuthority", "publicationAuthority",
                    "nativePlaybackAuthority", "providerMutationAuthority",
                ))
            ):
                continue
            for a in (follow.get("candidateAttempts") or [])[-8:]:
                if not isinstance(a, dict):
                    continue
                if (
                    a.get("candidateExperimentType") == "native-hls-master-receipt-v30"
                    and a.get("candidateVerdict") == "candidate_zero_stream"
                    and a.get("candidateExecutionObserved") is True
                    and a.get("candidateRestoredObserved") is True
                    and a.get("candidateDecodedVideoObserved") is False
                    and a.get("validatedRepair") is False
                    and a.get("publicationAllowed") is False
                    and str(a.get("candidateRunId") or "") == str(value.get("priorCandidateRunId"))
                    and a.get("candidateSourceSha") == value.get("priorCandidateSourceSha")
                    and a.get("candidateJsSha256") == value.get("priorCandidateJsSha256")
                ):
                    witnesses.append((parent, follow, a))
    if len(witnesses) != 1:
        raise ValueError("Brain V31 lacks unique V30 executed/restored zero witness")
    return {
        **{key: value.get(key) for key in V31_FINGERPRINT_KEYS},
        "schemaVersion": 1,
        "experimentFingerprint": expected,
        "brainSha": brain_sha,
        "candidateOnly": True,
        "generatedByBrain": True,
        "modelExecuted": False,
        "proofAuthority": False,
        "publicationAuthority": False,
        "nativePlaybackAuthority": False,
        "providerMutationAuthority": False,
    }


def _select_persisted_brain_hls_dedupe_experiment(
    provider: str,
    baseline_sha: str,
    *,
    source_sha: str = "",
    published_source: str = "",
) -> dict:
    """Prefer an exact unexecuted V31, otherwise replay a proven V31 on a new parent."""
    ledger = json.loads(BRAIN_LEDGER.read_text(encoding="utf-8"))
    plans = []
    for parent in (ledger.get("rows") or [])[:512]:
        if not isinstance(parent, dict) or parent.get("providerId") != provider:
            continue
        for plan in (parent.get("candidateFollowUpExperiments") or [])[:8]:
            if not isinstance(plan, dict) or plan.get("experimentType") != V31_EXPERIMENT_TYPE:
                continue
            if plan.get("transferKind") or plan.get("candidateAttempts"):
                continue
            try:
                checked = _validate_brain_hls_dedupe_experiment(
                    json.dumps(plan, sort_keys=True), provider, baseline_sha,
                )
            except (ValueError, KeyError, TypeError, json.JSONDecodeError):
                continue
            if SHA40.fullmatch(str(checked.get("brainSha") or "")):
                plans.append(checked)
    if len(plans) == 1:
        return plans[0]
    if len(plans) > 1:
        raise ValueError("Brain V31 exact experiment selection is ambiguous")

    if not SHA40.fullmatch(source_sha) or not _v31_transfer_structure_compatible(published_source):
        raise ValueError("Brain V31 current parent lacks transferable structural signature")

    candidates: list[tuple[int, str, dict, dict]] = []
    already_attempted = False
    for parent in (ledger.get("rows") or [])[:512]:
        if not isinstance(parent, dict) or parent.get("providerId") != provider:
            continue
        for plan in (parent.get("candidateFollowUpExperiments") or [])[:16]:
            if (
                not isinstance(plan, dict)
                or plan.get("experimentType") != V31_EXPERIMENT_TYPE
                or plan.get("transferKind")
                or str(plan.get("providerArtifactSha256") or "") == baseline_sha
            ):
                continue
            for transfer_attempt in (plan.get("candidateTransferAttempts") or [])[-8:]:
                if (
                    isinstance(transfer_attempt, dict)
                    and transfer_attempt.get("targetProviderArtifactSha256") == baseline_sha
                    and transfer_attempt.get("candidateSourceSha") == source_sha
                ):
                    already_attempted = True
            for attempt in (plan.get("candidateAttempts") or [])[-8:]:
                if not _v31_positive_attempt(plan, attempt):
                    continue
                try:
                    run_id = int(str(attempt.get("candidateRunId") or "0"))
                except ValueError:
                    continue
                candidates.append((
                    run_id,
                    str(plan.get("experimentFingerprint") or ""),
                    plan,
                    attempt,
                ))
    if already_attempted:
        raise ValueError("Brain V31 transfer already executed for current parent")
    if not candidates:
        raise ValueError("Brain V31 has no positive same-provider skill to transfer")
    candidates.sort(key=lambda item: (item[0], item[1]))
    _run, source_fp, source_plan, source_attempt = candidates[-1]
    transfer = {
        "schemaVersion": 1,
        "experimentType": V31_EXPERIMENT_TYPE,
        "providerId": provider,
        "fixture": str(source_plan.get("fixture") or ""),
        "requestType": str(source_plan.get("requestType") or ""),
        "sourceNiakvioSha": source_sha,
        "providerArtifactSha256": baseline_sha,
        "runtimeScope": BRAIN_RUNTIME_SCOPE,
        "evidencePattern": V31_TRANSFER_EVIDENCE_PATTERN,
        "transferKind": V31_TRANSFER_KIND,
        "transferSourceExperimentFingerprint": source_fp,
        "transferSourceCandidateRunId": str(source_attempt.get("candidateRunId") or ""),
        "transferSourceCandidateSourceSha": str(source_attempt.get("candidateSourceSha") or ""),
        "transferSourceCandidateJsSha256": str(source_attempt.get("candidateJsSha256") or ""),
        "brainSha": str(source_plan.get("brainSha") or ""),
        "candidateOnly": True,
        "generatedByBrain": True,
        "modelExecuted": False,
        "proofAuthority": False,
        "publicationAuthority": False,
        "nativePlaybackAuthority": False,
        "providerMutationAuthority": False,
    }
    transfer["experimentFingerprint"] = hashlib.sha256(json.dumps(
        {key: transfer.get(key) for key in V31_TRANSFER_FINGERPRINT_KEYS},
        sort_keys=True, separators=(",", ":"),
    ).encode("ascii")).hexdigest()
    return _validate_brain_hls_dedupe_experiment(
        json.dumps(transfer, sort_keys=True), provider, baseline_sha,
        target_source_sha=source_sha,
    )


def _select_persisted_brain_experiment(provider: str, baseline_sha: str) -> dict:
    if not BRAIN_LEDGER.is_file():
        raise ValueError("Brain native candidate experiment ledger missing")
    ledger = json.loads(BRAIN_LEDGER.read_text(encoding="utf-8"))
    if not isinstance(ledger, dict):
        raise ValueError("Brain native candidate experiment ledger invalid")
    if (
        ledger.get("authority") != "candidate-only"
        or ledger.get("publicationAuthority") is not False
        or ledger.get("providerMutationAuthority") is not False
    ):
        raise ValueError("Brain native candidate ledger authority mismatch")
    matches: list[dict] = []
    for row in ledger.get("rows") or []:
        if not isinstance(row, dict):
            continue
        if str(row.get("providerId") or "").strip().lower() != provider:
            continue
        if str(row.get("providerArtifactSha256") or "").strip().lower() != baseline_sha:
            continue
        try:
            validated = _validate_brain_experiment(
                json.dumps(row, sort_keys=True, separators=(",", ":")),
                provider,
                None,
            )
        except (ValueError, TypeError, json.JSONDecodeError):
            continue
        if not SHA40.fullmatch(str(validated.get("brainSha") or "")):
            continue
        matches.append(validated)
    if not matches:
        raise ValueError("no persisted Brain experiment matches exact published provider bytes")
    matches.sort(key=lambda row: (
        int(str(row.get("sourceRunId") or "0")),
        str(row.get("experimentFingerprint") or ""),
    ))
    return matches[-1]


def rows(manifest: Path, provider: str) -> tuple[dict, int]:
    data = json.loads(manifest.read_text(encoding="utf-8"))
    seen: set[str] = set()
    index = 0
    for row in data.get("scrapers") or []:
        if not isinstance(row, dict):
            continue
        name, filename = str(row.get("id") or "").strip().lower(), str(row.get("filename") or "").strip()
        if not name or not filename or name in seen:
            continue
        seen.add(name)
        if name == provider:
            if row.get("enabled") is not True:
                raise ValueError("candidate provider must be active")
            return row, index
        index += 1
    raise ValueError("candidate provider absent from selected manifest")


def js_path(manifest: Path, row: dict) -> Path:
    filename = str(row.get("filename") or "")
    if filename.startswith(("http://", "https://")):
        raise ValueError("candidate filename must be local")
    path = (manifest.parent / filename).resolve()
    relative = path.relative_to(ROOT)
    if not relative.parts or relative.parts[0] != "providers" or path.suffix != ".js" or not path.is_file():
        raise ValueError("candidate JS must be a local active provider")
    return path


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _canonical_episode_fixture(value: str) -> str:
    """Compare the source fixture to the native corpus without inventing identity.

    The native corpus prefixes a release year, while source-pinned Repair
    fixtures omit it. No arbitrary title/episode/season substitutions.
    """
    raw = str(value or "").strip().casefold()
    raw = re.sub(r"-(?:19|20)[0-9]{2}-(s[0-9]{2,3}e[0-9]{2,3})$", r"-\1", raw)
    return raw if re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*-s[0-9]{2,3}e[0-9]{2,3}", raw) else ""


def _stage_pinned_anime_json_family(provider: str, fixture: str) -> dict:
    """Select an authored family Lego from exact-source LKG in this workspace.

    This is deliberately separate from Brain LLM Core experiments and only
    supplies an isolated native *candidate*. It never promotes publication.
    """
    from rotating_corpus import fixture_by_slug, canonical_lane
    from select_proven_anime_json_family_candidate_v1 import apply_candidate

    try:
        native_fixture = fixture_by_slug(fixture)
    except KeyError as exc:
        raise ValueError("unrecognized source-pinned native fixture") from exc
    if canonical_lane(native_fixture) != "anime":
        raise ValueError("source-pinned anime family requires an anime fixture")

    overrides_path = ROOT / "provider-overrides.json"
    registry_path = ROOT / "automation/provider-route-proof-lkg.json"
    overrides = json.loads(overrides_path.read_text(encoding="utf-8"))
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    changed, selected = apply_candidate(
        overrides, {"providers": []}, {provider}, lkg=registry,
    )
    if not changed or len(selected) != 1 or selected[0].get("provider") != provider:
        raise ValueError("source-pinned JSON family not uniquely selected or already active")
    witness = selected[0]
    if (
        witness.get("sourcePinned") is not True
        or witness.get("candidateOnlyPrior") is not True
        or witness.get("liveRevalidationRequired") is not True
        or witness.get("freshPlaybackEvidence") is not False
        or witness.get("sourceEvidence") != "persisted-exact-source-route-proof-lkg"
        or not SHA64.fullmatch(str(witness.get("sourceSha256") or ""))
        or _canonical_episode_fixture(str(witness.get("sourceFixture") or "")) == ""
        or _canonical_episode_fixture(str(witness["sourceFixture"])) != _canonical_episode_fixture(fixture)
    ):
        raise ValueError("source-pinned JSON family fixture/provenance mismatch")
    lego = witness["lego"]
    selected_options = overrides["provider_patches"][provider]["provider_lego_options"][lego]
    if (
        selected_options.get("mode") != "catalogue_json_seasons_v1"
        or selected_options.get("base") != "https://" + str(witness.get("baseHost") or "")
    ):
        raise ValueError("source-pinned JSON family materialization options invalid")
    overrides_path.write_text(
        json.dumps(overrides, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return witness


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--provider", required=True)
    p.add_argument("--manifest", required=True)
    p.add_argument("--source-sha", default="")
    p.add_argument("--output", default="automation/native-candidate-remat-proof.json")
    p.add_argument("--verify-staging", action="store_true")
    p.add_argument("--client-root", default="")
    p.add_argument("--required-marker", default="")
    p.add_argument("--brain-experiment-json", default="")
    p.add_argument("--target-fixture", default="")
    args = p.parse_args()

    required_marker = args.required_marker.strip()
    if required_marker not in REQUIRED_MARKERS:
        raise ValueError("unsupported source-owned native candidate marker")
    provider = args.provider.strip().lower()
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,79}", provider):
        raise ValueError("invalid provider")
    manifest = (ROOT / args.manifest).resolve()
    if manifest not in {(ROOT / "manifest.json").resolve(), (ROOT / "vf/manifest.json").resolve()}:
        raise ValueError("unsupported manifest projection")
    output = (ROOT / args.output).resolve()
    output.relative_to(ROOT)
    row, index = rows(manifest, provider)
    local_js = js_path(manifest, row)

    if args.verify_staging:
        proof = json.loads(output.read_text(encoding="utf-8"))
        if (
            proof.get("provider") != provider
            or proof.get("manifest") != args.manifest
            or proof.get("requiredCoreMarker", "") != required_marker
            or (
                required_marker == ANIME_JSON_FAMILY_MARKER
                and proof.get("nativeTargetFixture") != args.target_fixture
            )
        ):
            raise ValueError("candidate provenance mismatch")
        candidate_sha = str(proof.get("candidateJsSha256") or "")
        if not re.fullmatch(r"[a-f0-9]{64}", candidate_sha) or sha256(local_js) != candidate_sha:
            raise ValueError("candidate source bytes diverged")
        if required_marker and required_marker not in local_js.read_text(encoding="utf-8"):
            raise ValueError("required generic Core marker absent from staged candidate source")
        if not args.client_root:
            raise ValueError("official client checkout required")
        # The native stage filters to NIAKVIO_PROVIDER_SCOPE_MATRIX *before*
        # assigning pNNN.js indexes. The single-provider candidate must be p000.
        scope_raw = os.environ.get("NIAKVIO_PROVIDER_SCOPE_MATRIX", "").strip()
        if not scope_raw:
            raise ValueError("candidate requires exact native provider scope")
        scope_path = Path(scope_raw).resolve()
        scope_path.relative_to(ROOT)
        scope = json.loads(scope_path.read_text(encoding="utf-8"))
        stage_ids = [str(v.get("manifestId") or v.get("provider") or "").strip().lower()
                     for v in scope.get("rows") or [] if isinstance(v, dict)]
        if stage_ids != [provider] or int(scope.get("providerCount") or 0) != 1:
            raise ValueError("candidate staging scope must contain exactly the requested provider")
        asset = Path(args.client_root).resolve() / "app/src/androidTest/assets/niakvio/p000.js"
        if not asset.is_file() or sha256(asset) != candidate_sha:
            raise ValueError("candidate bytes not actually staged in official NuvioTV test")
        proof["officialTvTestAssetByteMatched"] = True
        proof["productionPlaybackVerified"] = False
        proof["publicationAllowed"] = False
        write(output, proof)
        print(f"FIELD_NATIVE_CANDIDATE_STAGED provider={provider} sha256={candidate_sha} matched=true publication=false", flush=True)
        return

    source_sha = args.source_sha.strip().lower()
    actual_source = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip().lower()
    if not re.fullmatch(r"[a-f0-9]{40}", source_sha) or source_sha != actual_source:
        raise ValueError("candidate requires exact source checkout SHA")
    if os.environ.get("NUVIO_PROVIDER_V3_CONTEXT") != "workspace":
        raise ValueError("candidate requires ephemeral workspace materialization")
    baseline_sha = sha256(local_js)
    validate_source_episode_oracle_scope(
        required_marker, provider, args.target_fixture,
        local_js.read_text(encoding="utf-8"),
    )
    if required_marker == ANIME_JSON_FAMILY_MARKER and args.brain_experiment_json.strip():
        raise ValueError("source-owned JSON family may not accept a Brain experiment payload")
    if args.brain_experiment_json.strip():
        if required_marker == V31_MARKER:
            brain_experiment = _validate_brain_hls_dedupe_experiment(
                args.brain_experiment_json, provider, baseline_sha,
                target_source_sha=source_sha,
            )
        elif required_marker == V30_MARKER:
            brain_experiment = _validate_brain_hls_receipt_experiment(
                args.brain_experiment_json, provider, baseline_sha
            )
        else:
            brain_experiment = _validate_brain_experiment(
                args.brain_experiment_json, provider, source_sha
            )
    elif required_marker == BRAIN_MARKER:
        # Older source-pinned native evidence is bound to exact published JS.
        brain_experiment = _select_persisted_brain_experiment(provider, baseline_sha)
    elif required_marker == V30_MARKER:
        brain_experiment = _select_persisted_brain_hls_receipt_experiment(provider, baseline_sha)
    elif required_marker == V31_MARKER:
        brain_experiment = _select_persisted_brain_hls_dedupe_experiment(
            provider, baseline_sha, source_sha=source_sha,
            published_source=local_js.read_text(encoding="utf-8"),
        )
    else:
        brain_experiment = None
    if (
        brain_experiment
        and required_marker == V31_MARKER
        and brain_experiment.get("transferKind") == V31_TRANSFER_KIND
        and not _v31_transfer_structure_compatible(local_js.read_text(encoding="utf-8"))
    ):
        raise ValueError("Brain V31 transfer current-parent structure changed before materialization")
    if brain_experiment and required_marker not in {BRAIN_MARKER, V30_MARKER, V31_MARKER}:
        raise ValueError("Brain native experiment requires its source-owned Core marker")
    if not brain_experiment and required_marker in {BRAIN_MARKER, V30_MARKER, V31_MARKER}:
        raise ValueError("Brain native marker requires a Brain experiment")
    family_witness = (
        _stage_pinned_anime_json_family(provider, args.target_fixture)
        if required_marker == ANIME_JSON_FAMILY_MARKER else None
    )
    child_env = os.environ.copy()
    if brain_experiment:
        if brain_experiment["providerArtifactSha256"] != baseline_sha:
            raise ValueError("Brain candidate observed artifact is not the current published baseline")
        selected_env = (
            "NIAKVIO_NATIVE_BRAIN_HLS_RECEIPT_DEDUPE" if required_marker == V31_MARKER
            else "NIAKVIO_NATIVE_BRAIN_HLS_ROOT_RECEIPT" if required_marker == V30_MARKER
            else "NIAKVIO_NATIVE_BRAIN_ORIGIN_PRIORITY"
        )
        child_env[selected_env] = json.dumps(
            brain_experiment, sort_keys=True, separators=(",", ":")
        )
    subprocess.run(
        [sys.executable, "scripts/materialize_provider_v3_one.py", provider],
        cwd=ROOT, check=True, timeout=240, env=child_env,
    )
    updated_row, _ = rows(manifest, provider)
    candidate_path = js_path(manifest, updated_row)
    candidate_sha = sha256(candidate_path)
    candidate_source = candidate_path.read_text(encoding="utf-8")
    if candidate_sha == baseline_sha or MARKER not in candidate_source:
        raise ValueError("candidate did not rematerialize changed ProviderBase bytes")
    if required_marker and required_marker not in candidate_source:
        raise ValueError("candidate did not materialize required source-owned Core marker")
    if family_witness and not (
        "NIAKVIO_CATALOGUE_JSON_SEASONS_SOURCE_FAMILY_V1" in candidate_source
        and 'c.mode==="catalogue_json_seasons_v1"' in candidate_source
    ):
        raise ValueError("source-pinned JSON family selection did not reach executable candidate")
    if family_witness:
        prior_run = exact_source_family_zero_witness(
            provider, args.target_fixture, candidate_sha,
            str(family_witness.get("sourceSha256") or ""),
        )
        if prior_run:
            raise ValueError(
                "exact native source-family candidate already returned zero streams "
                f"on this fixture in official TV run {prior_run}; require changed "
                "candidate bytes or new causal source/fixture evidence"
            )
    if brain_experiment:
        fingerprint = brain_experiment["experimentFingerprint"]
        data_marker = (
            "nativeHlsReceiptDedupeV31" if required_marker == V31_MARKER
            else "nativeHlsRootReceiptV30" if required_marker == V30_MARKER
            else "nativeBlockingOriginPriority"
        )
        if data_marker not in candidate_source or fingerprint not in candidate_source:
            raise ValueError("Brain candidate experiment was not compiled into Provider DATA")
    proof = {
        "schemaVersion": 1, "provider": provider, "manifest": args.manifest,
        "sourceNiakvioSha": source_sha, "publishedBaselineJsSha256": baseline_sha,
        "candidateJsSha256": candidate_sha, "candidateByteChanged": True,
        "requiredCoreMarker": required_marker,
        "nativeTargetFixture": args.target_fixture if family_witness else "",
        "candidateSourceFamily": family_witness.get("family", "") if family_witness else "",
        "candidateSourceFixture": family_witness.get("sourceFixture", "") if family_witness else "",
        "candidateSourceSha256": family_witness.get("sourceSha256", "") if family_witness else "",
        "candidateSourceEvidence": family_witness.get("sourceEvidence", "") if family_witness else "",
        "familyPriorRevalidationRequired": bool(family_witness),
        "generatedByBrain": bool(brain_experiment), "generatedByProviderBase": True,
        "brainExperimentFingerprint": (
            brain_experiment["experimentFingerprint"] if brain_experiment else ""
        ),
        "brainPreferredHosts": (
            brain_experiment.get("preferredHosts", []) if brain_experiment else []
        ),
        "brainDeprioritizedHosts": (
            brain_experiment.get("deprioritizedHosts", []) if brain_experiment else []
        ),
        "brainExperimentType": (
            str(brain_experiment.get("experimentType") or "") if brain_experiment else ""
        ),
        "brainSha": (
            str(brain_experiment.get("brainSha") or "") if brain_experiment else ""
        ),
        "brainEvidenceSourceNiakvioSha": (
            str(brain_experiment.get("sourceNiakvioSha") or "") if brain_experiment else ""
        ),
        "brainEvidenceSourceRunId": (
            str(brain_experiment.get("sourceRunId") or "") if brain_experiment else ""
        ),
        "brainObservedBaselineJsSha256": (
            str(brain_experiment.get("providerArtifactSha256") or "") if brain_experiment else ""
        ),
        "brainTransferKind": (
            str(brain_experiment.get("transferKind") or "") if brain_experiment else ""
        ),
        "brainTransferSourceExperimentFingerprint": (
            str(brain_experiment.get("transferSourceExperimentFingerprint") or "") if brain_experiment else ""
        ),
        "brainTransferSourceCandidateRunId": (
            str(brain_experiment.get("transferSourceCandidateRunId") or "") if brain_experiment else ""
        ),
        "brainTransferSourceCandidateSourceSha": (
            str(brain_experiment.get("transferSourceCandidateSourceSha") or "") if brain_experiment else ""
        ),
        "brainTransferSourceCandidateJsSha256": (
            str(brain_experiment.get("transferSourceCandidateJsSha256") or "") if brain_experiment else ""
        ),
        "officialTvTestAssetByteMatched": False, "productionPlaybackVerified": False,
        "publicationAllowed": False,
    }
    write(output, proof)
    print(f"FIELD_NATIVE_CANDIDATE_REMAT provider={provider} from={baseline_sha} to={candidate_sha} marker=true publication=false", flush=True)


if __name__ == "__main__":
    main()
