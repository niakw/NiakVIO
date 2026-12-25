#!/usr/bin/env python3
"""Current pending onboarding providers must be exact minimizer fixed-points before live proof."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str((ROOT / "scripts").resolve()))
from provider_v3_minimizer import minimize_text, validate_transform

PENDING_MODES = {"bulk_onboarding_pending", "onboarding_pending_learning"}
MANIFESTS = (
    "manifest.json",
    "vf/manifest.json",
    "no-anime/manifest.json",
    "vf-no-anime/manifest.json",
)

provenance = json.loads((ROOT / "PROVENANCE.json").read_text(encoding="utf-8"))
rows: dict[str, dict[str, object]] = {}
for manifest_name in MANIFESTS:
    manifest = json.loads((ROOT / manifest_name).read_text(encoding="utf-8"))
    for row in manifest.get("scrapers") or []:
        if not isinstance(row, dict):
            continue
        pid = str(row.get("id") or "").strip().casefold().replace("_", "-")
        if not pid:
            continue
        relative = str(row.get("filename") or "").replace("../", "", 1)
        expected = rows.setdefault(pid, {"enabled": row.get("enabled"), "files": set()})
        assert expected["enabled"] == row.get("enabled"), (pid, manifest_name, "enabled-mismatch")
        expected["files"].add(relative)

checked = []
for pid in sorted(rows):
    meta = (provenance.get("providers") or {}).get(pid) or {}
    if str(meta.get("activation_mode") or "") not in PENDING_MODES:
        continue
    row = rows[pid]
    assert row["enabled"] is False, pid
    files = row["files"]
    assert len(files) == 1, (pid, sorted(files))
    relative = next(iter(files))
    assert relative.startswith("provider-disabled/"), (pid, relative)
    path = ROOT / relative
    assert path.is_file(), (pid, relative)
    text = path.read_text(encoding="utf-8")
    result = minimize_text(text)
    validate_transform(text, result.text)
    assert result.text == text, f"{pid}: pending bytes are not minimizer fixed-point"
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    assert str(meta.get("sha256") or "").casefold() == digest, (pid, "provenance-sha")
    assert str(meta.get("published_filename") or "").replace("../", "", 1) == relative, (
        pid,
        "provenance-path",
    )
    checked.append(pid)

assert "hdfull" not in rows, "HDFull requires login and must be archived, not pending"
print("PENDING_PROVIDER_MINIMIZER_OK providers=" + (",".join(checked) or "none"))
