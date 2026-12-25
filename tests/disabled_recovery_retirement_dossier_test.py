#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_disabled_recovery_retirement_dossier as dossier

payload = dossier.build(ROOT)
assert payload["readOnly"] is True
for key in ("proofAuthority", "executionAuthority", "mutationAuthority", "publicationAuthority"):
    assert payload[key] is False, key
assert payload["deletionPerformed"] is False
assert payload["requiresOperatorApproval"] is True
assert payload["summary"]["retirementCandidates"] == 23, payload["summary"]
assert payload["summary"]["keptOut"] == ["wookafr"], payload["summary"]
assert len(payload["providers"]) == 23
providers = {row["provider"] for row in payload["providers"]}
assert "wookafr" not in providers
assert "hdfull" not in providers
for row in payload["providers"]:
    assert row["decision"] == "retire_historical_asset", row
    assert row["reversible"] is True and row["requiresOperatorApproval"] is True
    assert row["deletionPerformed"] is False
    assert row["productionMutationAllowed"] is False
    assert row["reactivationAllowed"] is False
    assert row["latestRunId"], row
    assert row["asset"] and row["assetSha256"], row

json_path = ROOT / "automation/disabled-recovery-retirement-dossier.json"
md_path = ROOT / "docs/DISABLED_RECOVERY_RETIREMENT_DOSSIER_2026-12-25.md"
assert json.loads(json_path.read_text(encoding="utf-8")) == payload
markdown = dossier.render_markdown(payload)
assert md_path.read_text(encoding="utf-8") == markdown
assert "Aucune suppression" in markdown
assert "| `wookafr` |" not in markdown
assert markdown.count("| `") >= 23

with tempfile.TemporaryDirectory() as tmp:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/build_disabled_recovery_retirement_dossier.py")],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "FIELD_DISABLED_RECOVERY_RETIREMENT_DOSSIER" in result.stdout
    assert "deletion=false" in result.stdout

print("Disabled recovery retirement dossier tests passed")
