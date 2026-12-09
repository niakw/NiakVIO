#!/usr/bin/env python3
"""The targeted Fast inspector must see France-only bundles selected by the sweep."""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
script = ROOT / "scripts/inspect_provider_fast_bundle_plans.py"
spec = importlib.util.spec_from_file_location("fast_bundle_union", script)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def row(name: str, file: str, enabled: bool = True):
    return {"id": name, "enabled": enabled, "filename": file}


with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    (root / "providers").mkdir()
    (root / "provider-disabled").mkdir()
    (root / "vf").mkdir()
    for name in ("global.js", "shared.js", "france.js", "wrong.js"):
        (root / "providers" / name).write_text("async function getStreams(){return []}\n", encoding="utf-8")
    (root / "provider-disabled/off.js").write_text("disabled", encoding="utf-8")

    global_rows = [row("global-case", "providers/global.js"), row("shared", "providers/shared.js")]
    vf_rows = [
        row("france-only-case", "../providers/france.js"),
        row("shared", "../providers/shared.js"),
        row("disabled-only", "../provider-disabled/off.js", False),
    ]
    (root / "manifest.json").write_text(json.dumps({"scrapers": global_rows}))
    (root / "vf/manifest.json").write_text(json.dumps({"scrapers": vf_rows}))
    rows = mod.active_bundle_rows(root)
    assert set(rows) == {"global-case", "shared", "france-only-case"}, rows
    assert rows["france-only-case"]["filename"] == "providers/france.js", rows
    assert (root / rows["france-only-case"]["filename"]).is_file()
    assert rows["shared"]["filename"] == "providers/shared.js"
    assert "disabled-only" not in rows

    # Shared IDs with different paths are real integrity errors, not an
    # excuse to silently fall back to Global or fabricate a bundle.
    vf_rows[1] = row("shared", "../providers/wrong.js")
    (root / "vf/manifest.json").write_text(json.dumps({"scrapers": vf_rows}))
    try:
        mod.active_bundle_rows(root)
    except RuntimeError as err:
        assert "projection asset or enabled state mismatch" in str(err), err
    else:
        raise AssertionError("contradictory Global+France asset accepted")
print(
    "FIELD_TEST_PROVIDER_FAST_BUNDLE_UNION global_only=1 france_only=1 "
    "shared=1 disabled_excluded=true contradictions_rejected=true "
    "wrong_bundle_missing=false"
)
