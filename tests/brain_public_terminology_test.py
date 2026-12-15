#!/usr/bin/env python3
"""Authoritative Brain architecture prose uses neutral Bloc terminology."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUTHORITATIVE = [
    ROOT / "MEMORY.md",
    ROOT / "BRAIN_REPAIR_ARCHITECTURE.md",
    ROOT / "BRAIN_REPAIR_ROADMAP.md",
    ROOT / "PROVIDER_FAMILY_ARCHITECTURE.md",
    ROOT / "docs" / "BRAIN_REPAIR_EXECUTION_ROADMAP.md",
]
def assert_neutral_public_wording(path: Path) -> str:
    """Fail with the exact source line, never leak content from project memory."""
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"\bLego(?:s)?\b", re.IGNORECASE)
    for line_no, line in enumerate(text.splitlines(), 1):
        if pattern.search(line):
            raise AssertionError(
                f"{path.relative_to(ROOT)}:{line_no}: use neutral Bloc terminology"
            )
    return text


for path in AUTHORITATIVE:
    text = assert_neutral_public_wording(path)
    assert "Bloc" in text or "bloc" in text, path

ADDITIONAL_PUBLIC = [
    ROOT / ".github" / "workflows" / "provider-fast-repair.yml",
    ROOT / "automation" / "provider-v3-architecture.json",
]
for path in ADDITIONAL_PUBLIC:
    assert_neutral_public_wording(path)

print("FIELD_BRAIN_PUBLIC_TERMINOLOGY neutral_bloc=true brand_term=false")
