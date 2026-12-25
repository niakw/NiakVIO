#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_hdfull_onboarding_preflight as preflight


blocked = preflight.build_preflight(ROOT, env={})
assert blocked["status"] == "blocked_waiting_operator_secrets", blocked
assert blocked["readOnly"] is True and blocked["networkUsed"] is False
assert blocked["loginAttempted"] is False and blocked["activationAllowed"] is False
for key in ("proofAuthority", "mutationAuthority", "publicationAuthority"):
    assert blocked[key] is False, key
assert all(blocked["checks"].values()), blocked["checks"]
assert blocked["blockers"] == [
    "operator_secret_missing:HDFULL_USERNAME",
    "operator_secret_missing:HDFULL_PASSWORD",
], blocked["blockers"]
assert blocked["operatorSecrets"]["presentCount"] == 0
assert blocked["operatorSecrets"]["valuesPrinted"] is False
assert blocked["catalog"]["enabled"] is False
assert blocked["manifest"]["enabled"] is False
assert blocked["provenance"]["checkStatus"] == "pending_learning"
assert blocked["provenance"]["activationMode"] == "onboarding_pending_learning"
assert blocked["provenance"]["activationEligible"] is False

ready = preflight.build_preflight(
    ROOT, env={"HDFULL_USERNAME": "operator-user", "HDFULL_PASSWORD": "operator-pass"}
)
assert ready["status"] == "ready_for_operator_authorized_onboarding_lab", ready
assert ready["activationAllowed"] is False
assert ready["operatorSecrets"]["presentCount"] == 2
serialized = json.dumps(ready)
assert "operator-user" not in serialized and "operator-pass" not in serialized

partial = preflight.build_preflight(ROOT, env={"HDFULL_USERNAME": "operator-user"})
assert partial["status"] == "blocked_waiting_operator_secrets"
assert partial["operatorSecrets"]["missing"] == ["HDFULL_PASSWORD"]

recorded_path = ROOT / "automation/hdfull-onboarding-preflight.json"
recorded = json.loads(recorded_path.read_text(encoding="utf-8"))
assert recorded == preflight.build_preflight(ROOT, env={})

with tempfile.TemporaryDirectory() as tmp:
    out = Path(tmp) / "preflight.json"
    env = dict(os.environ)
    env.pop("HDFULL_USERNAME", None)
    env.pop("HDFULL_PASSWORD", None)
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/check_hdfull_onboarding_preflight.py"),
            "--root",
            str(ROOT),
            "--json-output",
            str(out),
        ],
        check=True,
        cwd=ROOT,
        env=env,
    )
    written = json.loads(out.read_text(encoding="utf-8"))
    assert written == blocked

workflow = (ROOT / ".github/workflows/provider-hdfull-preflight.yml").read_text(encoding="utf-8")
assert "workflow_dispatch:" in workflow
assert "HDFULL_USERNAME: ${{ secrets.HDFULL_USERNAME }}" in workflow
assert "HDFULL_PASSWORD: ${{ secrets.HDFULL_PASSWORD }}" in workflow
assert "permissions:\n  contents: read" in workflow
assert "scripts/check_hdfull_onboarding_preflight.py" in workflow
assert "activation_allowed=false" in workflow
assert "git diff --exit-code -- manifest.json provider_catalog.json PROVENANCE.json provider-overrides.json provider-disabled" in workflow
assert "contents: write" not in workflow
assert "networkUsed" in workflow and "loginAttempted" in workflow

print("HDFull onboarding preflight tests passed")
