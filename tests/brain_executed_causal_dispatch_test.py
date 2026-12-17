#!/usr/bin/env python3
"""Dispatch only the eight current-byte, source-retested next causal profiles."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
s=(ROOT/".github/workflows/brain-executed-causal-learning-dispatch.yml").read_text(encoding="utf-8")
assert s.count("gh workflow run brain-learning-lab.yml")==1
for provider in ("hexa","fsharetv","hianime","flixer","moviebite","neonflix","vidlink","shuttletv"):
    assert ('"'+provider+'"') in s,provider
assert "current_sha256(Path.cwd(),provider)" in s
assert 'row.get("sourceProviderArtifactSha256")!=actual' in s
assert 'row.get("lastRepairRunId")!="50046709897"' in s
assert '"external_player_script_request_bootstrap_v1"' in s
assert '"document_request_contract_mining_v2"' in s
assert "for cohort in \"$EXTERNAL\" \"$DOCUMENT\"; do" in s
assert "-f target_providers=\"$cohort\"" in s
assert "-f architecture_force=false -f publish_proposal=false" in s
assert "cancel-in-progress: false" in s
assert "actions: write" in s
assert "publication=false native_certified=false" in s
for forbidden in ("git push", "materialize_provider_v3_all.py",
                  "provider-fast-trigger.json", "run_provider_repair_pipeline_v6.py"):
    assert forbidden not in s
print("FIELD_TEST_BRAIN_EXECUTED_CAUSAL_DISPATCH families=2 providers=8 current_bytes=true explicit_learning=true no_publication=true")
