#!/usr/bin/env python3
"""Dispatch only one current-byte, source-retested next causal profile, on manual request."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
s = (ROOT / ".github/workflows/brain-executed-causal-learning-dispatch.yml").read_text(encoding="utf-8")

assert "workflow_dispatch:" in s
assert "\n  push:" not in s
assert "\n  workflow_run:" not in s
assert "\n  schedule:" not in s
assert "default: hexa" in s
assert s.count("gh workflow run brain-learning-lab.yml") == 1
assert '-f target_provider="$PROVIDER"' in s
assert "-f slot_remaining_minutes=\"$BUDGET\"" in s
assert "current_sha256(Path.cwd(), raw)" in s
assert "historical_source_sha=" in s
assert s.count("sourceProviderArtifactSha256") == 1
assert 'sourceProviderArtifactSha256") !=' not in s
assert "lastRepairRunId" not in s
assert 'row.get("owner") != "LEARN" or row.get("status") != "pending"' in s
for profile in (
    "external_player_script_request_bootstrap_v1",
    "document_request_contract_mining_v2",
):
    assert profile in s, profile
assert "current census/plan source mismatch" in s
assert "provider is outside the current Learning cohort" in s
assert "invalid Learning dispatch provider id" in s
assert "Learning dispatch budget must be 1-60 minutes" in s
assert "-f architecture_force=false" in s
assert "-f publish_proposal=false" in s
assert "cancel-in-progress: false" in s
assert "actions: write" in s
assert "publication=false native_certified=false" in s
for forbidden in (
    "git push",
    "materialize_provider_v3_all.py",
    "provider-fast-trigger.json",
    "run_provider_repair_pipeline_v6.py",
    "hexa\",\"fsharetv",
):
    assert forbidden not in s, forbidden
print("FIELD_TEST_BRAIN_EXECUTED_CAUSAL_DISPATCH single_provider=true current_bytes=true manual_only=true no_publication=true")
