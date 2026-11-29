#!/usr/bin/env python3
from __future__ import annotations
import base64
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from persist_brain_native_candidate_verdict import persist_verdict

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    artifacts = root / "artifacts"
    artifacts.mkdir()
    ledger = root / "ledger.json"
    provider = "french-manga"
    fingerprint = "a" * 64
    baseline = "b" * 64
    candidate = "c" * 64
    source = "d" * 40
    run_id = "44670000001"
    provider64 = base64.b64encode(provider.encode()).decode().rstrip("=")
    ledger.write_text(json.dumps({
        "schemaVersion": 1,
        "authority": "candidate-only",
        "publicationAuthority": False,
        "providerMutationAuthority": False,
        "rows": [{
            "experimentFingerprint": fingerprint,
            "providerId": provider,
            "fixture": "jujutsu-kaisen-s01e01",
            "requestType": "anime",
            "providerArtifactSha256": baseline,
            "candidateOnly": True,
            "generatedByBrain": True,
            "proofAuthority": False,
            "publicationAuthority": False,
            "nativePlaybackAuthority": False,
            "providerMutationAuthority": False,
        }],
    }), encoding="utf-8")
    (artifacts / "native-candidate-remat-proof.json").write_text(json.dumps({
        "provider": provider,
        "sourceNiakvioSha": source,
        "publishedBaselineJsSha256": baseline,
        "candidateJsSha256": candidate,
        "candidateByteChanged": True,
        "generatedByBrain": True,
        "generatedByProviderBase": True,
        "brainExperimentFingerprint": fingerprint,
        "brainObservedBaselineJsSha256": baseline,
        "officialTvTestAssetByteMatched": True,
        "productionPlaybackVerified": False,
        "publicationAllowed": False,
    }), encoding="utf-8")
    (artifacts / "tv-native-corpus-test.log").write_text(
        f"FIELD_NATIVE_CANDIDATE_RUNTIME_BYTE_CHECK client=tv provider64={provider64} sha256={candidate} matched=true runtime=official_plugin_manager production_playback_authority=false\n"
        f"FIELD_NATIVE_CANDIDATE_RUNTIME_RESULT client=tv provider64={provider64} sha256={candidate} count=1 runtime=official_plugin_manager authority=diagnostic_only\n"
        f"FIELD_NATIVE_CANDIDATE_RESTORED client=tv provider64={provider64} exact_previous_state=true diagnostic_only=true\n",
        encoding="utf-8",
    )
    (artifacts / "tv-native-corpus-test-brain.json").write_text(json.dumps({
        "schemaVersion": 5,
        "extractionHealthyObservations": [{
            "client": "tv", "provider": provider, "fixture": "jujutsu-kaisen-s01e01",
            "requestType": "anime", "returnedCount": 1,
        }],
        "observations": [{
            "client": "tv", "provider": provider, "fixture": "jujutsu-kaisen-s01e01",
            "requestType": "anime", "observationLayer": "player", "failureClass": "healthy",
            "playerVideoFormatObserved": True,
            "playerAudioTrackLanguages": "fr",
            "transportAudioTrackLanguages": "",
            "playerSubtitleTrackLanguages": "fr,en",
            "transportSubtitleTrackLanguages": "",
        }],
    }), encoding="utf-8")

    attempt = persist_verdict(artifacts, ledger, source, run_id)
    assert attempt["candidateVerdict"] == "candidate_terminal_decode_observed"
    assert attempt["candidateExecutionObserved"] is True
    assert attempt["candidateRestoredObserved"] is True
    assert attempt["candidateExtractionNonEmpty"] is True
    assert attempt["candidateTerminalReaderHealthy"] is True
    assert attempt["candidateDecodedVideoObserved"] is True
    assert attempt["candidateFrAudioObserved"] is True
    updated = json.loads(ledger.read_text(encoding="utf-8"))
    row = updated["rows"][0]
    assert row["lastCandidateValidatedRepair"] is False
    assert row["candidateAttempts"][-1]["publicationAllowed"] is False
    assert "http://" not in ledger.read_text(encoding="utf-8")
    assert "https://" not in ledger.read_text(encoding="utf-8")

    # V30 must persist under the *follow-up*, never poison V29's original
    # candidate attempts or reset a previously evaluated source fingerprint.
    negative = dict(row["candidateAttempts"][-1])
    negative["candidateVerdict"] = "candidate_zero_stream"
    negative["candidateRuntimeReturnedCount"] = 0
    negative["candidateExtractionNonEmpty"] = False
    negative["candidateTerminalReaderHealthy"] = False
    negative["candidateDecodedVideoObserved"] = False
    row["candidateAttempts"] = [negative]
    followup_fingerprint = "f" * 64
    row["candidateFollowUpExperiments"] = [{
        "experimentFingerprint": followup_fingerprint,
        "experimentType": "native-hls-master-receipt-v30",
        "providerId": provider, "fixture": row["fixture"],
        "requestType": row["requestType"],
        "providerArtifactSha256": baseline,
        "sourceNiakvioSha": source, "sourceRunId": "44669003629",
        "officialClientSha": "a" * 40,
        "priorCandidateRunId": run_id,
        "priorCandidateSourceSha": source,
        "priorCandidateJsSha256": candidate,
        "candidateOnly": True, "generatedByBrain": True,
        "proofAuthority": False, "publicationAuthority": False,
        "nativePlaybackAuthority": False, "providerMutationAuthority": False,
    }]
    ledger.write_text(json.dumps(updated), encoding="utf-8")
    v30_sha = "e" * 64
    v30_source = "1" * 40
    v30_run = "44670000002"
    (artifacts / "native-candidate-remat-proof.json").write_text(json.dumps({
        "provider": provider, "sourceNiakvioSha": v30_source,
        "publishedBaselineJsSha256": baseline,
        "candidateJsSha256": v30_sha,
        "candidateByteChanged": True, "generatedByBrain": True,
        "generatedByProviderBase": True,
        "brainExperimentFingerprint": followup_fingerprint,
        "brainExperimentType": "native-hls-master-receipt-v30",
        "brainObservedBaselineJsSha256": baseline,
        "officialTvTestAssetByteMatched": True,
        "productionPlaybackVerified": False, "publicationAllowed": False,
    }), encoding="utf-8")
    (artifacts / "tv-native-corpus-test.log").write_text(
        f"FIELD_NATIVE_CANDIDATE_RUNTIME_BYTE_CHECK client=tv provider64={provider64} sha256={v30_sha} matched=true runtime=official_plugin_manager production_playback_authority=false\\n"
        f"FIELD_NATIVE_CANDIDATE_RUNTIME_RESULT client=tv provider64={provider64} sha256={v30_sha} count=0 runtime=official_plugin_manager authority=diagnostic_only\\n"
        f"FIELD_NATIVE_CANDIDATE_RESTORED client=tv provider64={provider64} exact_previous_state=true diagnostic_only=true\\n",
        encoding="utf-8",
    )
    (artifacts / "tv-native-corpus-test-brain.json").write_text(json.dumps({
        "schemaVersion": 5, "extractionHealthyObservations": [], "observations": [],
    }), encoding="utf-8")
    v30_attempt = persist_verdict(artifacts, ledger, v30_source, v30_run)
    assert v30_attempt["candidateVerdict"] == "candidate_zero_stream"
    assert v30_attempt["candidateExperimentType"] == "native-hls-master-receipt-v30"
    after = json.loads(ledger.read_text(encoding="utf-8"))["rows"][0]
    assert after["candidateAttempts"] == [negative], "V29 negative must be retained"
    followup = after["candidateFollowUpExperiments"][0]
    assert followup["candidateAttempts"][-1]["candidateRunId"] == v30_run
    assert followup["candidateAttempts"][-1]["validatedRepair"] is False
    assert followup["candidateAttempts"][-1]["publicationAllowed"] is False


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    artifacts = root / "artifacts"
    artifacts.mkdir()
    ledger = root / "ledger.json"
    provider = "french-manga"
    source_fp = "8" * 64
    transfer_fp = "9" * 64
    source_baseline = "2" * 64
    target_baseline = "7" * 64
    source_candidate = "6" * 64
    target_candidate = "5" * 64
    source_candidate_sha = "3" * 40
    target_source_sha = "4" * 40
    source_run = "44753273273"
    target_run = "49999999991"
    provider64 = base64.b64encode(provider.encode()).decode().rstrip("=")
    source_plan = {
        "experimentFingerprint": source_fp,
        "experimentType": "native-hls-master-receipt-dedupe-v31",
        "providerId": provider, "fixture": "jujutsu-kaisen-s01e01",
        "requestType": "anime", "providerArtifactSha256": source_baseline,
        "candidateOnly": True, "generatedByBrain": True,
        "proofAuthority": False, "publicationAuthority": False,
        "nativePlaybackAuthority": False, "providerMutationAuthority": False,
        "candidateAttempts": [{
            "candidateRunId": source_run,
            "candidateExperimentType": "native-hls-master-receipt-dedupe-v31",
            "candidateSourceSha": source_candidate_sha,
            "candidateJsSha256": source_candidate,
            "candidateExecutionObserved": True,
            "candidateRuntimeReturnedCount": 2,
            "candidateRestoredObserved": True,
            "candidateExtractionNonEmpty": True,
            "candidateTerminalReaderHealthy": True,
            "candidateDecodedVideoObserved": True,
            "candidateAudioLanguages": [],
            "candidateSubtitleLanguages": [],
            "candidateFrAudioObserved": False,
            "candidateVerdict": "candidate_terminal_decode_observed",
            "validatedRepair": False,
            "publicationAllowed": False,
        }],
    }
    ledger.write_text(json.dumps({
        "schemaVersion": 1, "authority": "candidate-only",
        "publicationAuthority": False, "providerMutationAuthority": False,
        "rows": [{
            "providerId": provider,
            "providerArtifactSha256": source_baseline,
            "candidateFollowUpExperiments": [source_plan],
        }],
    }), encoding="utf-8")
    (artifacts / "native-candidate-remat-proof.json").write_text(json.dumps({
        "provider": provider, "sourceNiakvioSha": target_source_sha,
        "publishedBaselineJsSha256": target_baseline,
        "candidateJsSha256": target_candidate,
        "candidateByteChanged": True, "generatedByBrain": True,
        "generatedByProviderBase": True,
        "brainExperimentFingerprint": transfer_fp,
        "brainExperimentType": "native-hls-master-receipt-dedupe-v31",
        "brainObservedBaselineJsSha256": target_baseline,
        "brainTransferKind": "same-provider-current-parent-v31-positive",
        "brainTransferSourceExperimentFingerprint": source_fp,
        "brainTransferSourceCandidateRunId": source_run,
        "brainTransferSourceCandidateSourceSha": source_candidate_sha,
        "brainTransferSourceCandidateJsSha256": source_candidate,
        "officialTvTestAssetByteMatched": True,
        "productionPlaybackVerified": False, "publicationAllowed": False,
    }), encoding="utf-8")
    (artifacts / "tv-native-corpus-test.log").write_text(
        f"FIELD_NATIVE_CANDIDATE_RUNTIME_BYTE_CHECK client=tv provider64={provider64} sha256={target_candidate} matched=true runtime=official_plugin_manager production_playback_authority=false\n"
        f"FIELD_NATIVE_CANDIDATE_RUNTIME_RESULT client=tv provider64={provider64} sha256={target_candidate} count=2 runtime=official_plugin_manager authority=diagnostic_only\n"
        f"FIELD_NATIVE_CANDIDATE_RESTORED client=tv provider64={provider64} exact_previous_state=true diagnostic_only=true\n",
        encoding="utf-8",
    )
    (artifacts / "tv-native-corpus-test-brain.json").write_text(json.dumps({
        "schemaVersion": 5,
        "extractionHealthyObservations": [{
            "client": "tv", "provider": provider, "fixture": "jujutsu-kaisen-s01e01",
            "requestType": "anime", "returnedCount": 2,
        }],
        "observations": [{
            "client": "tv", "provider": provider, "fixture": "jujutsu-kaisen-s01e01",
            "requestType": "anime", "observationLayer": "player", "failureClass": "healthy",
            "playerVideoFormatObserved": True,
            "playerAudioTrackLanguages": "fr", "transportAudioTrackLanguages": "",
            "playerSubtitleTrackLanguages": "", "transportSubtitleTrackLanguages": "",
        }],
    }), encoding="utf-8")
    transfer_attempt = persist_verdict(
        artifacts, ledger, target_source_sha, target_run
    )
    assert transfer_attempt["candidateVerdict"] == "candidate_terminal_decode_observed"
    assert transfer_attempt["candidateFrAudioObserved"] is True
    assert transfer_attempt["candidateTransferKind"] == "same-provider-current-parent-v31-positive"
    updated = json.loads(ledger.read_text(encoding="utf-8"))
    persisted_source = updated["rows"][0]["candidateFollowUpExperiments"][0]
    assert persisted_source["candidateAttempts"][0]["candidateRunId"] == source_run
    assert persisted_source["candidateTransferAttempts"][-1]["candidateRunId"] == target_run
    assert persisted_source["candidateTransferAttempts"][-1]["targetProviderArtifactSha256"] == target_baseline
    assert persisted_source["lastTransferValidatedRepair"] is False
    assert "http://" not in ledger.read_text(encoding="utf-8")
    assert "https://" not in ledger.read_text(encoding="utf-8")

print("Brain native V29/V30/V31-transfer candidate verdict persistence contract passed")
