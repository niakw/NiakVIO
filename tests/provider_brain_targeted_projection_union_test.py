#!/usr/bin/env python3
"""Targeted Brain staging must preserve executable Global+France identities."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import stage_published as stage  # noqa: E402
import brain_repair_runtime as brain_runtime  # noqa: E402


with tempfile.TemporaryDirectory(prefix="niakvio-stage-union-") as tmp_name:
    tmp = Path(tmp_name)
    global_manifest = tmp / "manifest.json"
    vf_dir = tmp / "vf"
    vf_dir.mkdir()
    france_manifest = vf_dir / "manifest.json"

    global_manifest.write_text(
        json.dumps(
            {
                "scrapers": [
                    {
                        "id": "global-one",
                        "enabled": True,
                        "filename": "providers/global-one.js",
                    },
                    {
                        "id": "shared",
                        "enabled": True,
                        "filename": "providers/shared.js",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    providers = tmp / "providers"
    providers.mkdir()
    global_bytes = b"/* NIAKVIO_PROVIDER_BASE_OWNED_V3 */\nmodule.exports={};\n"
    france_bytes = b"/* NIAKVIO_PROVIDER_BASE_OWNED_V3 */\nmodule.exports={id:'fr'};\n"
    (providers / "global-one.js").write_bytes(global_bytes)
    (providers / "shared.js").write_bytes(global_bytes)
    (providers / "fr-only.js").write_bytes(france_bytes)
    (providers / "fr-off.js").write_bytes(france_bytes)
    sources_path = tmp / "sources.json"
    sources_path.write_text(json.dumps({"exclusions": {}}), encoding="utf-8")

    france_manifest.write_text(
        json.dumps(
            {
                "scrapers": [
                    {
                        "id": "shared",
                        "enabled": True,
                        "filename": "../providers/shared.js",
                    },
                    {
                        "id": "fr-only",
                        "enabled": True,
                        "filename": "../providers/fr-only.js",
                    },
                    {
                        "id": "fr-off",
                        "enabled": False,
                        "filename": "../providers/fr-off.js",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    rows = stage.targeted_projection_entries(
        {"global-one", "fr-only"},
        manifest_path=global_manifest,
        france_manifest_path=france_manifest,
    )
    by_id = {stage.canonical_id(row["id"]): row for row in rows}
    assert set(by_id) == {"global-one", "fr-only"}, by_id
    assert by_id["fr-only"]["filename"] == "providers/fr-only.js", by_id["fr-only"]

    try:
        stage.targeted_projection_entries(
            {"missing"},
            manifest_path=global_manifest,
            france_manifest_path=france_manifest,
        )
    except SystemExit as exc:
        assert "missing requested projection ids" in str(exc)
    else:
        raise AssertionError("missing targeted projection identity was silently accepted")

    try:
        stage.targeted_projection_entries(
            {"fr-off"},
            manifest_path=global_manifest,
            france_manifest_path=france_manifest,
        )
    except SystemExit as exc:
        assert "not active published Provider v3" in str(exc)
    else:
        raise AssertionError("disabled France-only provider was staged for Brain Repair")

    include_path = tmp / "targets.json"
    include_path.write_text(
        json.dumps({"targets": [{"id": "global-one"}, {"id": "fr-only"}]}),
        encoding="utf-8",
    )
    staged = tmp / "staged"
    original_root = stage.ROOT
    original_manifest = stage.MANIFEST_PATH
    original_sources = stage.SOURCES_PATH
    original_argv = list(sys.argv)
    try:
        stage.ROOT = tmp
        stage.MANIFEST_PATH = global_manifest
        stage.SOURCES_PATH = sources_path
        sys.argv = [
            "stage_published.py",
            "--stage", str(staged),
            "--include-file", str(include_path),
        ]
        assert stage.main() == 0
    finally:
        stage.ROOT = original_root
        stage.MANIFEST_PATH = original_manifest
        stage.SOURCES_PATH = original_sources
        sys.argv = original_argv

    registry = json.loads((staged / "candidates.json").read_text(encoding="utf-8"))
    candidates = {
        stage.canonical_id(row.get("canonical_id") or ""): row
        for row in registry.get("candidates") or []
    }
    assert set(candidates) == {"global-one", "fr-only"}, candidates
    import hashlib
    for provider_id, expected_bytes in {
        "global-one": global_bytes,
        "fr-only": france_bytes,
    }.items():
        candidate = candidates[provider_id]
        assert candidate.get("published_exact_bytes") is True, candidate
        assert candidate.get("sha256") == hashlib.sha256(expected_bytes).hexdigest(), candidate
        planner = brain_runtime._planner_candidate(candidate)
        assert planner["parentArtifactSha256"] == candidate["sha256"], planner
        assert planner["parentAuthority"] == "published-exact-current-bytes", planner

source = (ROOT / "scripts" / "stage_published.py").read_text(encoding="utf-8")
assert "projection_rows" in source
assert 'ROOT / "vf" / "manifest.json"' in source
assert "targeted published stage failed to materialize requested ids" in source
assert '"published_exact_bytes": True' in source
print("targeted Brain published stage preserves exact current parent identity across Global+France")
