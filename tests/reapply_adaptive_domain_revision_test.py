#!/usr/bin/env python3
"""Regression guard: no published bundle depends on the retired domain patcher."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reapply = load("reapply", ROOT / "scripts" / "reapply_published_overrides.py")
retired = ROOT / "scripts" / "provider_patches" / "adaptive_domain_recovery.py"
assert not retired.exists()
assert reapply.ADAPTIVE_DOMAIN_SCRIPT == retired

plain = b"module.exports={getStreams:async()=>[]};\n"
unchanged, records = reapply.reapply_adaptive_domain_revision(plain)
assert unchanged == plain and records == []

for folder in ("providers", "provider-bases"):
    for path in (ROOT / folder).glob("*.js"):
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert "NUVIO_ADAPTIVE_DOMAIN_RECOVERY_V1:BEGIN" not in text, path.name

print("adaptive domain revision retirement reapply test passed")
