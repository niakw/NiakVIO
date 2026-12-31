#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import enforce_provider_priority as enforce  # noqa: E402


def manifest(ids: list[str]) -> dict:
    return {"scrapers": [{"id": value, "enabled": value != "DISABLED"} for value in ids]}


with tempfile.TemporaryDirectory() as tmp:
    tmp_path = Path(tmp)
    ranking = tmp_path / "ranking.json"
    ranking.write_text(
        json.dumps({"order": {"general": ["beta", "alpha", "disabled"], "vf": ["gamma"]}}),
        encoding="utf-8",
    )
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest(["ALPHA", "DISABLED", "BETA"])), encoding="utf-8")
    original_ranking = enforce.RANKING
    enforce.RANKING = ranking
    try:
        assert enforce.reorder(path) is True
        rows = json.loads(path.read_text(encoding="utf-8"))["scrapers"]
        assert [row["id"] for row in rows] == ["BETA", "ALPHA", "DISABLED"], rows
        assert enforce.reorder(path) is False
    finally:
        enforce.RANKING = original_ranking

    # Without ranking evidence the legacy static priority remains the fallback.
    fallback = tmp_path / "fallback.json"
    fallback.write_text(json.dumps(manifest(["purstream", "other", "anime-sama"])), encoding="utf-8")
    original_ranking = enforce.RANKING
    enforce.RANKING = tmp_path / "missing.json"
    try:
        assert enforce.reorder(fallback) is True
        rows = json.loads(fallback.read_text(encoding="utf-8"))["scrapers"]
        assert [row["id"] for row in rows] == ["anime-sama", "purstream", "other"], rows
    finally:
        enforce.RANKING = original_ranking

print("provider priority enforcement tests passed")
