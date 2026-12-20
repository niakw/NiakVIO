#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("provider_hub_gate_test", ROOT / "scripts/provider_hub_gate.py")
assert spec and spec.loader
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)

assert gate.explicit_hub_url({"hub": "https://hub.example/"}) == "https://hub.example/"
assert gate.explicit_hub_url({"hub": None, "direct_candidates": ["https://direct.example/"]}) == ""
assert gate.explicit_hub_url({"hub": "https://hub.example/", "hub_status": "removed"}) == ""
assert gate.explicit_hub_url({"sources": [{"type": "redirect", "url": "https://redirect.example/"}]}) == ""
assert gate.explicit_hub_url({"sources": [{"type": "hub", "url": "https://source-hub.example/"}]}) == "https://source-hub.example/"
assert gate.provider_hub_status({"demo": {"hub": None}}, "demo")["hasHub"] is False
try:
    gate.require_provider_hub({"demo": {"hub": None}}, "demo")
except RuntimeError as exc:
    assert "no provider hub" in str(exc)
else:
    raise AssertionError("hub-free provider passed the reactivation gate")

workflow = (ROOT / ".github/workflows/provider-disabled-reactivation.yml").read_text(encoding="utf-8")
script = (ROOT / "scripts/reactivate_disabled_from_recovery.py").read_text(encoding="utf-8")
assert "scripts/reactivate_disabled_from_recovery.py" in workflow
assert "tests/provider_hub_reactivation_gate_test.py" in workflow
assert '".github/workflows/brain-disabled-recovery-lab.yml"' in workflow
assert 'workflow_name' not in workflow
assert "require_provider_hub" in script
print("provider hub reactivation gate contract passed")
