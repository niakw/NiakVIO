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

observations_payload = json.loads(
    (ROOT / "automation/disabled-recovery-observations.json").read_text(encoding="utf-8")
)
latest: dict[str, dict] = {}
for row in observations_payload["observations"]:
    provider = dashboard.canon(row.get("provider"))
    if provider:
        latest[provider] = row
expected_observed = sorted(latest)
assert payload["summary"]["currentDisabledCount"] == 2, payload["summary"]
assert payload["summary"]["recoveryQueueCount"] == 24, payload["summary"]
assert payload["summary"]["observedProviderCount"] == len(expected_observed), payload["summary"]
assert payload["summary"]["observedProviders"] == expected_observed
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
assert len(queue) == 24 and "wookafr" in queue and "allwish" in queue and "moviesmod" in queue
for provider, row in queue.items():
    observation = row["evidence"]["lastObservation"]
    assert observation == latest.get(provider), provider
    assert row["healthStatus"] == (observation.get("healthStatus") if observation else row["healthStatus"])
    assert row["learningLaunched"] == (
        bool(observation.get("learningLaunched")) if observation else False
    )
    assert row["candidateHealthObserved"] == (
        bool(observation.get("candidateHealthObserved")) if observation else False
    )
    assert row["candidateHealthStatus"] == (
        observation.get("candidateHealthStatus") if observation else None
    )
    assert row["candidateStreamsPlayable"] == (
        observation.get("candidateStreamsPlayable") if observation else None
    )
    assert row["candidateSha256"] == (observation.get("candidateSha256") if observation else None)
    assert row["candidateProofVerified"] == (
        bool(observation.get("candidateProofVerified")) if observation else False
    )
    expected_blocker, expected_next = dashboard.observation_blocker_and_next(observation)
    if row["brainLabEligible"] is not True:
        assert row["blocker"]["code"] == "brain_lab_not_eligible"
    elif observation:
        assert row["blocker"]["code"] == expected_blocker["code"], provider
        assert row["nextRun"]["action"] == expected_next["action"], provider
    assert row["autoAdvanceAllowed"] is False
    assert row["publicationAllowed"] is False
    assert row["productionExecutionAllowed"] is False

wookafr_observation = latest["wookafr"]
assert queue["wookafr"]["evidence"]["lastObservation"]["provider"] == "wookafr"
assert queue["wookafr"]["evidence"]["lastObservation"]["runId"] == wookafr_observation["runId"]
if wookafr_observation.get("candidateHealthObserved") is True:
    assert queue["wookafr"]["candidateHealthStatus"] == wookafr_observation["candidateHealthStatus"]
    assert queue["wookafr"]["candidateStreamsPlayable"] == wookafr_observation["candidateStreamsPlayable"]
    assert queue["wookafr"]["candidateSha256"] == wookafr_observation["candidateSha256"]
    assert queue["wookafr"]["candidateProofVerified"] == bool(
        wookafr_observation["candidateProofVerified"]
    )

synthetic_degraded = {
    "provider": "demo",
    "runId": "999",
    "disposition": "bounded_learning_repair",
    "candidateHealthObserved": True,
    "candidateHealthStatus": "degraded",
    "candidateStreamsPlayable": 0,
    "candidateSha256": "a" * 64,
    "candidateProofVerified": False,
}
blocker, next_run = dashboard.observation_blocker_and_next(synthetic_degraded)
assert blocker["code"] == "reconstructed_candidate_not_playable", blocker
assert next_run["action"] == "repair_candidate_stream_extraction_before_new_bounded_repair", next_run
assert next_run["requiresBrainLlm"] is False
assert dashboard.candidate_health_label(synthetic_degraded) == "degraded (0 flux)"

historical = {
    "provider": "demo",
    "runId": "1000",
    "disposition": "observation_only_historical_asset",
    "brainLlmCalled": False,
    "repairSkipped": True,
}
blocker, next_run = dashboard.observation_blocker_and_next(historical)
assert blocker["code"] == "historical_observation_only", blocker
assert next_run["action"] == "prepare_historical_retire_or_keep_decision", next_run
assert next_run["requiresBrainLlm"] is False
assert dashboard.candidate_health_label(historical) == "non observé (observation seule)"

transport = {
    "provider": "demo",
    "runId": "1001",
    "disposition": "transport_inconclusive_replay",
    "brainLlmCalled": False,
    "repairSkipped": True,
}
blocker, next_run = dashboard.observation_blocker_and_next(transport)
assert blocker["code"] == "transport_inconclusive"
assert next_run["action"] == "replay_observation_with_residential_transport"
assert next_run["requiresBrainLlm"] is False

for row in payload["currentDisabled"]:
    assert row["learningLaunched"] is False

markdown = dashboard.render_markdown(payload)
assert "Tableau de bord — providers désactivés" in markdown
assert "HDFull" not in markdown or "hdfull" in markdown
assert "| hdfull |" in markdown and "| videasy |" in markdown
assert "operator_secrets_required" in markdown
assert "51818921062" not in markdown
assert "| Santé de base |" in markdown and "| Santé candidat |" in markdown
assert "| Learning |" in markdown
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
