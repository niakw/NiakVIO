#!/usr/bin/env python3
"""One blocked source must not terminate or impersonate the sibling source receipt."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_provider_repair_pipeline_v6 as pipeline  # noqa: E402

with tempfile.TemporaryDirectory(prefix="provider-fast-failsoft-test-") as directory:
    result_path = Path(directory) / "target.json"
    commands = []

    def worker_run(cmd, **_kwargs):
        commands.append(list(cmd))
        provider = cmd[cmd.index("--provider") + 1]
        if provider == "blocked":
            raise subprocess.TimeoutExpired(cmd, timeout=1)
        out = Path(cmd[cmd.index("--out") + 1])
        out.write_text(json.dumps({
            "schemaVersion": 5,
            "method": "source-runtime-exact",
            "providers": [{
                "providerId": "positive",
                "status": "proven",
                "routes": ["/search/{query}"],
                "tasks": [{"fixture": "source-pinned", "streamCount": 1}],
            }],
        }), encoding="utf-8")
        return SimpleNamespace(returncode=0)

    with patch.object(pipeline.subprocess, "run", side_effect=worker_run):
        report = pipeline.run_targeted_route_recovery_fail_soft(
            ["blocked", "positive"], repair_workers=2,
            request_timeout=15, attempts=2, output_path=result_path,
        )

    assert result_path.is_file()
    assert report["providerCount"] == 2, report
    assert report["providersWithProvenRoutes"] == 1, report
    rows = {r["providerId"]: r for r in report["providers"]}
    assert rows["positive"]["routes"] == ["/search/{query}"]
    assert rows["positive"]["tasks"][0]["streamCount"] == 1
    assert rows["blocked"]["status"] == "route-recovery-timeout"
    assert not rows["blocked"]["routes"] and not rows["blocked"]["tasks"]
    assert set(cmd[cmd.index("--provider") + 1] for cmd in commands) == {"positive", "blocked"}

fast_source = (ROOT / "scripts/run_provider_repair_fast_targeted_v1.py").read_text()
v20_source = (ROOT / "scripts/run_provider_repair_fast_targeted_v20.py").read_text()
wrapper_source = (ROOT / "scripts/recover_provider_route_batch_failsoft.py").read_text()
assert '"scripts/recover_provider_route_batch_failsoft.py"' in fast_source
assert '"recover_provider_route_batch_failsoft.py"' in v20_source
assert "run_targeted_route_recovery_fail_soft" in wrapper_source
assert "output_path" in wrapper_source
print("PROVIDER_FAST_FAILSOFT_BATCH_OK sibling evidence retained, blocked isolated, V21.8 migration preserved")
