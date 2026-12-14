#!/usr/bin/env python3
"""Real source-family candidate ledger is diagnostic, secret-free, idempotent."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from persist_native_source_family_candidate import diagnostic, persist  # noqa: E402

SHA = "a" * 40
PRIOR_SHA = "b" * 64
BASE_SHA = "c" * 64
CANDIDATE_SHA = "d" * 64
RUN = "49320840617"
MARKER = "NIAKVIO_CATALOGUE_JSON_SEASONS_SOURCE_FAMILY_V1"
PROOF = {
    "provider": "neko-sama", "nativeTargetFixture": "jujutsu-kaisen-2020-s01e01",
    "candidateSourceFixture": "jujutsu-kaisen-s01e01",
    "candidateSourceSha256": PRIOR_SHA,
    "candidateJsSha256": CANDIDATE_SHA, "publishedBaselineJsSha256": BASE_SHA,
    "sourceNiakvioSha": SHA, "generatedByBrain": False,
    "generatedByProviderBase": True, "candidateByteChanged": True,
    "officialTvTestAssetByteMatched": True, "productionPlaybackVerified": False,
    "publicationAllowed": False, "familyPriorRevalidationRequired": True,
    "candidateSourceFamily": "catalogue-json-anime-seasons-v1",
    "candidateSourceEvidence": "persisted-exact-source-route-proof-lkg",
    "requiredCoreMarker": MARKER,
    "brainExperimentFingerprint": "", "brainExperimentType": "",
}


def archive(root: Path, proof: dict, log: str = "") -> Path:
    artifacts = root / "artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    (artifacts / "native-candidate-remat-proof.json").write_text(
        json.dumps(proof), encoding="utf-8"
    )
    if log:
        (artifacts / "tv-native-corpus-jjk.log").write_text(log, encoding="utf-8")
    return artifacts


def refused(root: Path, proof: dict) -> None:
    a = archive(root, proof)
    try:
        diagnostic(a, SHA, RUN)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid native candidate accepted")


with tempfile.TemporaryDirectory() as raw:
    root = Path(raw)
    a = archive(root, PROOF)
    unknown = diagnostic(a, SHA, RUN)
    assert unknown["status"] == "source-owned-candidate-runtime-unproven"
    assert unknown["officialTvTestAssetByteMatched"] is True
    assert unknown["runtimeByteMatched"] is False
    assert unknown["candidateRawStreamCount"] is None
    assert unknown["candidateExtractionState"] == "not_observed"
    assert unknown["nativeDecodedVideoCertified"] is False
    assert unknown["functionalRepairCertified"] is False
    for field, invalid in (
        ("sourceNiakvioSha", "0" * 40),
        ("candidateJsSha256", BASE_SHA),
        ("generatedByBrain", True),
        ("officialTvTestAssetByteMatched", False),
        ("publicationAllowed", True),
        ("candidateSourceFixture", "one-piece-s01e01"),
        ("candidateSourceFixture", "jujutsu-kaisen-s02e01"),
        ("requiredCoreMarker", "untrusted"),
        ("candidateSourceSha256", "0"),
    ):
        refused(root, {**PROOF, field: invalid})
    log = (
        "FIELD_NATIVE_CANDIDATE_RUNTIME_BYTE_CHECK client=tv sha256=" +
        CANDIDATE_SHA + " matched=true runtime=official_plugin_manager\n" +
        "FIELD_NATIVE_CANDIDATE_RUNTIME_RESULT client=tv sha256=" +
        CANDIDATE_SHA + " count=2 authority=diagnostic_only\n" +
        "FIELD_NATIVE_CANDIDATE_RESTORED client=tv\n" +
        "Authorization=Bearer SECRET_COOKIE\n" +
        "https://cdn.invalid/master.m3u8?token=SECRET_SIGNED_HLS\n"
    )
    a = archive(root, PROOF, log)
    ledger = root / "family.json"
    first = persist(a, ledger, SHA, RUN)
    assert first["status"] == "source-owned-candidate-runtime-attested"
    assert all(first[k] for k in (
        "runtimeByteMatched", "runtimeResultObserved", "runtimeRestoredObserved"
    ))
    assert first["candidateRawStreamCount"] == 2
    assert first["candidateExtractionState"] == "native_stream_rows_unverified"
    assert first["nativeDecodedVideoCertified"] is False
    assert first["nativeIdentityCertified"] is False
    assert first["functionalRepairCertified"] is False
    persist(a, ledger, SHA, RUN)
    saved = ledger.read_text(encoding="utf-8")
    assert len(json.loads(saved)["rows"]) == 1
    assert not any(word in saved for word in (
        "SECRET_COOKIE", "SECRET_SIGNED_HLS", "master.m3u8", "Bearer",
    ))
    (a / "tv-native-corpus-jjk.log").write_text(
        "FIELD_NATIVE_CANDIDATE_RUNTIME_RESULT client=tv count=2\n",
        encoding="utf-8"
    )
    try:
        persist(a, ledger, SHA, RUN)
    except ValueError:
        pass
    else:
        raise AssertionError("conflicting duplicate source candidate accepted")
# A persisted, official-TV exact-byte zero is a causal negative, not an
# invitation to replay unchanged code on the same episode. New candidate
# bytes, fixture or upstream source digest must remain eligible.
from prepare_native_candidate_remat import exact_source_family_zero_witness  # noqa: E402

with tempfile.TemporaryDirectory() as raw:
    ledger = Path(raw) / "native-history.json"
    rejected = {
        "schemaVersion": 1,
        "authority": "native-source-family-candidate-diagnostic-only",
        "publicationAuthority": False,
        "nativePlaybackAuthority": False,
        "providerMutationAuthority": False,
        "rows": [{
            "nativeRunId": "49326759352", "provider": "neko-sama",
            "nativeFixture": "jujutsu-kaisen-2020-s01e01",
            "candidateJsSha256": CANDIDATE_SHA,
            "upstreamSourceSha256": PRIOR_SHA,
            "sourceFamily": "catalogue-json-anime-seasons-v1",
            "status": "source-owned-candidate-runtime-attested",
            "candidateExtractionState": "native_zero_stream",
            "candidateRawStreamCount": 0,
            "officialTvTestAssetByteMatched": True,
            "runtimeByteMatched": True,
            "runtimeResultObserved": True,
            "runtimeRestoredObserved": True,
            "nativeDecodedVideoCertified": False,
            "nativeIdentityCertified": False,
            "functionalRepairCertified": False,
            "publicationAllowed": False,
        }],
    }
    def witness(data, *, provider="neko-sama", fixture="jujutsu-kaisen-2020-s01e01",
                digest=CANDIDATE_SHA, source=PRIOR_SHA):
        ledger.write_text(json.dumps(data), encoding="utf-8")
        return exact_source_family_zero_witness(
            provider, fixture, digest, source, ledger_path=ledger
        )

    assert witness(rejected) == "49326759352"
    assert witness(rejected, digest="e"*64) == ""
    assert witness(rejected, fixture="spy-x-family-2022-s01e01") == ""
    assert witness(rejected, source="e"*64) == ""
    assert witness(rejected, provider="purstream") == ""
    for key, invalid in (
        ("runtimeByteMatched", False), ("runtimeResultObserved", False),
        ("runtimeRestoredObserved", False), ("candidateRawStreamCount", 2),
        ("candidateRawStreamCount", False), ("candidateExtractionState", "not_observed"),
        ("status", "source-owned-candidate-runtime-unproven"),
        ("functionalRepairCertified", True), ("publicationAllowed", True),
        ("nativeDecodedVideoCertified", True),
    ):
        state = json.loads(json.dumps(rejected))
        state["rows"][0][key] = invalid
        assert witness(state) == "", (key, invalid)
    state = json.loads(json.dumps(rejected))
    state["publicationAuthority"] = True
    try:
        witness(state)
    except ValueError:
        pass
    else:
        raise AssertionError("untrusted native ledger allowed to suppress replay")

print("NATIVE_SOURCE_FAMILY_HISTORY_OK current_candidate=true secrets_absent=true native_decode_false=true exact_repeat_guard=true")
