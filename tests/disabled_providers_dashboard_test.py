#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_disabled_providers_dashboard as dashboard


payload = dashboard.build_dashboard(ROOT)
assert payload["readOnly"] is True
for key in ("proofAuthority", "executionAuthority", "mutationAuthority", "publicationAuthority"):
    assert payload[key] is False, key
assert payload["summary"]["currentDisabledCount"] == 2, payload["summary"]
assert payload["summary"]["recoveryQueueCount"] == 24, payload["summary"]
assert payload["summary"]["observedProviderCount"] == 6, payload["summary"]
assert payload["summary"]["observedProviders"] == ["allwish", "coflix", "moviesmod", "vidfast", "vostfree", "wookafr"]
assert payload["summary"]["currentDisabledWithMediaProof"] == 0

current = {row["provider"]: row for row in payload["currentDisabled"]}
assert set(current) == {"hdfull", "videasy"}, current
assert current["hdfull"]["blocker"]["code"] == "operator_secrets_required"
assert current["hdfull"]["nextRun"]["action"].startswith("operator_supplies_github_secrets")
assert current["hdfull"]["productionExecutionAllowed"] is False
assert current["hdfull"]["publicationAllowed"] is False
assert current["videasy"]["blocker"]["code"] == "upstream_shutdown"
assert current["videasy"]["lifecycle"]["purgeAfter"] == "2026-12-31"
assert current["videasy"]["catalog"]["fileSha256"] == current["videasy"]["provenance"]["sha256"]

queue = {row["provider"]: row for row in payload["recoveryQueue"]}
assert "wookafr" in queue and "allwish" in queue and "moviesmod" in queue
assert queue["wookafr"]["blocker"]["code"] == "reconstructed_candidate_not_playable"
assert queue["wookafr"]["nextRun"]["action"] == "repair_candidate_stream_extraction_before_new_bounded_repair"
assert queue["wookafr"]["nextRun"]["requiresBrainLlm"] is False
assert queue["wookafr"]["candidateHealthObserved"] is True
assert queue["wookafr"]["candidateHealthStatus"] == "degraded"
assert queue["wookafr"]["candidateStreamsPlayable"] == 0
assert queue["wookafr"]["candidateSha256"] == "209124638d928ad290202679b42451a7fcc79cbfdba7c3eebc762be8cde9123a"
assert queue["wookafr"]["candidateProofVerified"] is False
assert queue["wookafr"]["evidence"]["lastObservation"]["runId"] == "51826159881"
assert queue["wookafr"]["evidence"]["lastObservation"]["disposition"] == "bounded_learning_repair"
assert queue["wookafr"]["evidence"]["lastObservation"]["brainLlmCalled"] is True
assert queue["wookafr"]["evidence"]["lastObservation"]["repairSkipped"] is False
assert queue["allwish"]["blocker"]["code"] == "repair_remained_on_disabled_baseline"
assert queue["allwish"]["nextRun"]["requiresBrainLlm"] is False
assert queue["allwish"]["evidence"]["lastObservation"]["brainLlmCalled"] is True
assert queue["allwish"]["evidence"]["lastObservation"]["brainGuidanceRows"] == 0
assert queue["moviesmod"]["blocker"]["code"] == "transport_inconclusive"
assert queue["moviesmod"]["nextRun"]["action"] == "replay_observation_with_residential_transport"
assert queue["moviesmod"]["nextRun"]["requiresBrainLlm"] is False
assert queue["moviesmod"]["evidence"]["lastObservation"]["runId"] == "51822928358"
assert queue["moviesmod"]["evidence"]["lastObservation"]["artifactId"] == 17863330720
assert queue["moviesmod"]["evidence"]["lastObservation"]["artifactDigest"].startswith("sha256:3b1f5885")
assert queue["moviesmod"]["evidence"]["lastObservation"]["brainLlmCalled"] is False
assert queue["moviesmod"]["evidence"]["lastObservation"]["deterministicTransportLane"] is True
assert queue["4khdhub"]["nextRun"]["action"] == "schedule_bounded_disabled_bytes_observation"
assert queue["wookafr"]["healthStatus"] == "healthy"
assert queue["wookafr"]["learningLaunched"] is True
assert queue["moviesmod"]["healthStatus"] == "blocked"
assert queue["moviesmod"]["learningLaunched"] is False
assert queue["coflix"]["healthStatus"] == "unavailable"
assert queue["coflix"]["evidence"]["lastObservation"]["runId"] == "51826159844"
assert queue["coflix"]["evidence"]["lastObservation"]["brainLlmCalled"] is False
assert queue["vostfree"]["healthStatus"] == "provider_unreachable"
assert queue["vostfree"]["evidence"]["lastObservation"]["runId"] == "51826159933"
assert queue["vostfree"]["evidence"]["lastObservation"]["brainLlmCalled"] is False
assert queue["vidfast"]["healthStatus"] == "blocked"
assert queue["vidfast"]["evidence"]["lastObservation"]["runId"] == "51826160064"
assert queue["vidfast"]["evidence"]["lastObservation"]["brainLlmCalled"] is False
assert queue["vidfast"]["nextRun"]["requiresBrainLlm"] is False
for row in payload["currentDisabled"]:
    assert row["learningLaunched"] is False
for row in payload["recoveryQueue"]:
    assert row["autoAdvanceAllowed"] is False
    assert row["publicationAllowed"] is False
    assert row["productionExecutionAllowed"] is False

markdown = dashboard.render_markdown(payload)
assert "Tableau de bord — providers désactivés" in markdown
assert "HDFull" not in markdown or "hdfull" in markdown
assert "| hdfull |" in markdown and "| videasy |" in markdown
assert "operator_secrets_required" in markdown
assert "51818921062" not in markdown
assert "51822928358" in markdown
assert "| Santé de base |" in markdown and "| Santé candidat |" in markdown
assert "| Learning |" in markdown
assert "degraded (0 flux)" in markdown
assert markdown.count("non lancé") >= 25
assert "Aucune activation, réparation ou publication" in markdown
assert "secret" not in markdown.lower() or "operator_secrets_required" in markdown

with tempfile.TemporaryDirectory() as tmp:
    json_out = Path(tmp) / "dashboard.json"
    md_out = Path(tmp) / "dashboard.md"
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/build_disabled_providers_dashboard.py"),
            "--root",
            str(ROOT),
            "--json-output",
            str(json_out),
            "--markdown-output",
            str(md_out),
        ],
        check=True,
        cwd=ROOT,
    )
    written = json.loads(json_out.read_text(encoding="utf-8"))
    assert written == payload
    assert md_out.read_text(encoding="utf-8") == markdown

print("Disabled providers dashboard tests passed")
