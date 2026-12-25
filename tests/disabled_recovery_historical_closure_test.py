#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import plan_disabled_recovery_historical_closure as closure

payload = closure.build(ROOT)
assert payload["readOnly"] is True
for key in ("proofAuthority", "executionAuthority", "mutationAuthority", "publicationAuthority"):
    assert payload[key] is False, key
summary = payload["summary"]
assert summary["queueCount"] == 24, summary
assert summary["observedCount"] >= 6, summary
assert summary["unobservedCount"] == 24 - summary["observedCount"], summary
assert summary["brainLlmRequiredCount"] == 0, summary
assert summary["deletionPerformed"] is False, summary
assert summary["autoReactivationAllowed"] is False, summary
assert sum(summary["decisionCounts"].values()) == 24, summary
providers = {row["provider"]: row for row in payload["providers"]}
assert len(providers) == 24
assert providers["wookafr"]["observed"] is True
assert providers["wookafr"]["decision"] in {
    "keep_for_bounded_candidate_extraction_repair",
    "keep_for_candidate_proof_review",
    "keep_for_operator_reactivation_review",
}, providers["wookafr"]
if providers["wookafr"]["decision"] == "keep_for_candidate_proof_review":
    assert providers["wookafr"]["candidateHealthStatus"] == "healthy"
    assert providers["wookafr"]["candidateStreamsPlayable"] > 0
    assert providers["wookafr"]["candidateProofVerified"] is False
synthetic_degraded = closure.decide(
    {"provider": "demo", "lastDominantIssue": "timeout"},
    {
        "healthStatus": "degraded",
        "disposition": "bounded_learning_repair",
        "candidateHealthObserved": True,
        "candidateHealthStatus": "degraded",
        "candidateStreamsPlayable": 0,
        "candidateProofVerified": False,
    },
)
assert synthetic_degraded["decision"] == "keep_for_bounded_candidate_extraction_repair"
assert synthetic_degraded["automated"] is False
synthetic_healthy_unverified = closure.decide(
    {"provider": "demo", "lastDominantIssue": "timeout"},
    {
        "healthStatus": "healthy",
        "disposition": "bounded_learning_repair",
        "candidateHealthObserved": True,
        "candidateHealthStatus": "healthy",
        "candidateStreamsPlayable": 2,
        "candidateProofVerified": False,
    },
)
assert synthetic_healthy_unverified["decision"] == "keep_for_candidate_proof_review"
assert synthetic_healthy_unverified["automated"] is False
synthetic_observe = closure.decide(
    {"provider": "demo", "lastDominantIssue": "provider_waf_challenge"}, None
)
assert synthetic_observe["decision"] == "observe_once_observation_only"
assert synthetic_observe["automated"] is True
synthetic_retire = closure.decide(
    {"provider": "demo", "lastDominantIssue": "provider_network_zero_result"}, None
)
assert synthetic_retire["decision"] == "retire_historical_asset"
assert synthetic_retire["automated"] is False
synthetic_obs_only = closure.decide(
    {"provider": "demo", "lastDominantIssue": "timeout"},
    {
        "healthStatus": "no_streams",
        "disposition": "observation_only_historical_asset",
        "candidateHealthObserved": False,
        "candidateProofVerified": False,
    },
)
assert synthetic_obs_only["decision"] == "retire_historical_asset"

if providers["wookafr"]["decision"] == "keep_for_bounded_candidate_extraction_repair":
    assert providers["wookafr"]["candidateStreamsPlayable"] == 0
    assert providers["wookafr"]["candidateHealthStatus"] != "healthy"
assert "aer" not in providers
for row in payload["providers"]:
    assert row["requiresBrainLlm"] is False, row
    assert row["deletionPerformed"] is False, row
    assert row["productionMutationAllowed"] is False, row
    assert row["reactivationAllowed"] is False, row
    if row["observed"]:
        assert row["decision"] != "observe_once_observation_only", row
    else:
        assert row["decision"] in {"retire_historical_asset", "observe_once_observation_only"}, row

if providers["anime-ultime"]["observed"] is False:
    assert providers["anime-ultime"]["decision"] == "retire_historical_asset", providers["anime-ultime"]
if providers["4khdhub"]["observed"] is False:
    assert providers["4khdhub"]["decision"] == "retire_historical_asset", providers["4khdhub"]
if providers["animesalt"]["observed"] is False:
    assert providers["animesalt"]["decision"] == "observe_once_observation_only", providers["animesalt"]

json_path = ROOT / "automation/disabled-recovery-historical-closure.json"
md_path = ROOT / "docs/BRAIN_DISABLED_RECOVERY_HISTORICAL_CLOSURE_2026-12-25.md"
assert json.loads(json_path.read_text(encoding="utf-8")) == payload
markdown = closure.render_markdown(payload)
assert md_path.read_text(encoding="utf-8") == markdown
assert "Aucune suppression" in markdown
assert "brainLlmRequiredCount=0" in markdown
assert "| wookafr |" in markdown

with tempfile.TemporaryDirectory() as tmp:
    json_out = Path(tmp) / "closure.json"
    md_out = Path(tmp) / "closure.md"
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/plan_disabled_recovery_historical_closure.py"),
            "--root",
            str(ROOT),
            "--json-output",
            str(json_out),
            "--markdown-output",
            str(md_out),
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0, result.stderr
    assert "FIELD_DISABLED_RECOVERY_HISTORICAL_CLOSURE" in result.stdout, result.stdout
    assert "brain_llm_required=0" in result.stdout and "deletion=false" in result.stdout, result.stdout
    assert json.loads(json_out.read_text(encoding="utf-8")) == payload
    assert md_out.read_text(encoding="utf-8") == markdown

gate = (ROOT / ".github/workflows/github-actions-gate.yml").read_text(encoding="utf-8")
assert "python3 tests/disabled_recovery_historical_closure_test.py" in gate
print("Disabled recovery historical closure plan tests passed")
