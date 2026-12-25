#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from classify_disabled_recovery_disposition import classify
from classify_disabled_recovery_transport import classify_transport_gate

FIXTURES = ROOT / "tests/fixtures/disabled-recovery/real-artifacts"
paths = sorted(FIXTURES.glob("*.json"))
assert [p.name for p in paths] == [
    "allwish-51816152141.json",
    "moviesmod-51816753848.json",
    "moviesmod-51818921062.json",
    "moviesmod-51822928358.json",
    "wookafr-51815216819.json",
    "wookafr-51826159881.json",
], paths

fixtures = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in paths}
for name, fixture in fixtures.items():
    raw = json.dumps(fixture, ensure_ascii=False).lower()
    assert "http://" not in raw and "https://" not in raw, name
    assert "password" not in raw and "authorization" not in raw, name
    assert fixture["schemaVersion"] == 1
    assert fixture["fixtureAuthority"] == "real-github-actions-artifact-excerpt-v1"
    provenance = fixture["provenance"]
    assert provenance["runId"] and provenance["artifactId"], name
    assert provenance["artifactDigest"].startswith("sha256:"), name
    assert provenance["sourceCommit"], name
    assert fixture["health"]["results"], name
    assert fixture["disposition"]["publicationAuthority"] is False
    assert fixture["disposition"]["directMutationAuthority"] is False
    assert fixture["candidate"]["initial"]["disabled_recovery_exact_bytes"] is True
    assert fixture["candidate"]["initial"]["production_execution_allowed"] is False
    assert fixture["candidate"]["initial"]["publication_allowed"] is False
    for extra_key in ("candidateHealth", "candidateProof"):
        if fixture.get(extra_key) is not None:
            assert fixture[extra_key], (name, extra_key)
    if fixture.get("candidateProof"):
        for flag in ("proofAuthority", "mutationAuthority", "publicationAuthority"):
            assert fixture["candidateProof"][flag] is False, (name, flag)
            assert fixture["candidateProof"]["productionExecutionAllowed"] is False, name

for name, fixture in fixtures.items():
    disposition = fixture["disposition"]
    provider = fixture["provenance"]["provider"]
    classification_health = fixture.get("candidateHealth") or fixture["health"]
    replayed = classify(
        classification_health,
        fixture["guidance"],
        provider,
        residential_transport_active=bool(disposition["residentialTransportActive"]),
        candidate_sha=str(disposition.get("learningCandidateSha256") or ""),
    )
    if (fixture.get("transportGate") or {}).get("transportInconclusive") is True:
        gate, transport_disposition = classify_transport_gate(
            fixture["health"], provider, residential_transport_active=True
        )
        assert gate == fixture["transportGate"], name
        assert transport_disposition == disposition, name
        assert gate["brainLlmCalled"] is False and gate["repairSkipped"] is True
        assert gate["nextAction"] == "transport_inconclusive_replay"
        for key in ("brainLlmCalled", "deterministicTransportLane", "repairSkipped"):
            assert replayed.get(key) is None, (name, key)
        expected_base = {
            key: value
            for key, value in disposition.items()
            if key not in {"brainLlmCalled", "deterministicTransportLane", "repairSkipped"}
        }
        assert replayed == expected_base, name
    else:
        assert replayed == disposition, name

wookafr = fixtures["wookafr-51815216819"]["disposition"]
assert wookafr["nextAction"] == "cross_fixture_payload_conflict"
assert wookafr["crossFixtureDuplicateDuration"] is True
assert wookafr["baselineCandidateMismatch"] is True
assert wookafr["guidanceSuppressedByPayloadConflict"] is True
assert wookafr["guidanceSuppressedByBaselineMismatch"] is True
assert wookafr["repairRequired"] is False
assert fixtures["wookafr-51815216819"]["candidate"]["reconstructed"]["sha256"] not in {
    fixtures["wookafr-51815216819"]["candidate"]["initial"]["sha256"]
}

allwish = fixtures["allwish-51816152141"]["disposition"]
assert allwish["nextAction"] == "candidate_baseline_replay"
assert allwish["baselineCandidateMismatch"] is True
assert allwish["brainGuidanceRows"] == 0 and allwish["brainAbstained"] is True
assert allwish["repairRequired"] is False

moviesmod_old = fixtures["moviesmod-51816753848"]["disposition"]
assert moviesmod_old["nextAction"] == "transport_inconclusive_replay"
assert moviesmod_old["guidanceSuppressedByTransport"] is True
assert moviesmod_old["repairRequired"] is False

moviesmod_latest = fixtures["moviesmod-51818921062"]
assert moviesmod_latest["disposition"]["nextAction"] == "transport_inconclusive_replay"
assert moviesmod_latest["disposition"]["deterministicTransportLane"] is True
assert moviesmod_latest["disposition"]["brainLlmCalled"] is False
assert moviesmod_latest["disposition"]["repairSkipped"] is True
assert moviesmod_latest["candidate"]["reconstructed"] is None

moviesmod_51822928358 = fixtures["moviesmod-51822928358"]
assert moviesmod_51822928358["disposition"]["nextAction"] == "transport_inconclusive_replay"
assert moviesmod_51822928358["disposition"]["deterministicTransportLane"] is True
assert moviesmod_51822928358["disposition"]["brainLlmCalled"] is False
assert moviesmod_51822928358["disposition"]["repairSkipped"] is True
assert moviesmod_51822928358["health"]["results"][0]["status"] == "blocked"
assert moviesmod_51822928358["candidate"]["reconstructed"] is None
assert moviesmod_51822928358["candidate"]["initial"]["sha256"] == "1dd3cc8e0719e4ce65843cb334c31042b7881b3878a7270fac283b2a28e42ff8"

wookafr_51826159881 = fixtures["wookafr-51826159881"]
assert wookafr_51826159881["provenance"]["artifactId"] == 17864908438
assert wookafr_51826159881["health"]["results"][0]["status"] == "healthy"
assert wookafr_51826159881["health"]["results"][0]["evidence"]["streams_playable"] == 2
assert wookafr_51826159881["candidateHealth"]["results"][0]["status"] == "degraded"
assert wookafr_51826159881["candidateHealth"]["results"][0]["sha256"] == "209124638d928ad290202679b42451a7fcc79cbfdba7c3eebc762be8cde9123a"
assert wookafr_51826159881["candidateHealth"]["results"][0]["evidence"]["streams_playable"] == 0
assert wookafr_51826159881["candidateHealth"]["results"][0]["evidence"]["identity_verified_streams"] == 0
assert wookafr_51826159881["disposition"]["nextAction"] == "bounded_learning_repair"
assert wookafr_51826159881["disposition"]["repairRequired"] is True
assert wookafr_51826159881["disposition"]["observedHealthSha256"] == "209124638d928ad290202679b42451a7fcc79cbfdba7c3eebc762be8cde9123a"
assert wookafr_51826159881["disposition"]["learningCandidateSha256"] == "209124638d928ad290202679b42451a7fcc79cbfdba7c3eebc762be8cde9123a"
assert wookafr_51826159881["candidate"]["initial"]["sha256"] == "0e418d356676d6a08f45831a330cfdac39ecb29e5ae82dd38d36d4f1eaaa871e"
assert wookafr_51826159881["candidate"]["reconstructed"]["sha256"] == "209124638d928ad290202679b42451a7fcc79cbfdba7c3eebc762be8cde9123a"
assert wookafr_51826159881["candidateProof"]["proofVerified"] is False
assert wookafr_51826159881["candidateProof"]["status"] == "candidate_proof_rejected"
assert wookafr_51826159881["candidateProof"]["candidateSha256"] == "209124638d928ad290202679b42451a7fcc79cbfdba7c3eebc762be8cde9123a"
assert wookafr_51826159881["candidateProof"]["disabledBaselineSha256"] == "0e418d356676d6a08f45831a330cfdac39ecb29e5ae82dd38d36d4f1eaaa871e"
assert wookafr_51826159881["candidateProof"]["healthStatus"] == "degraded"
assert wookafr_51826159881["candidateProof"]["streamsPlayable"] == 0
assert wookafr_51826159881["outcomeProof"]["healthStatus"] == "healthy"
assert wookafr_51826159881["outcomeProof"]["streamsPlayable"] == 2

print("Disabled recovery real artifact regression fixtures passed")
