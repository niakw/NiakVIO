#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("add_provider", ROOT / "scripts" / "add_provider.py")
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def exercise(*, enabled: bool) -> tuple[dict, dict, list[tuple[str, str]]]:
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        manifest = root / "manifest.json"
        vf_manifest = root / "vf" / "manifest.json"
        provenance = root / "PROVENANCE.json"
        overrides = root / "provider-overrides.json"
        hubs = root / "provider-hubs.json"
        work = root / ".provider-onboarding"
        write(manifest, {"scrapers": [{"id": "demo", "enabled": enabled, "filename": "provider-disabled/old.js"}]})
        write(vf_manifest, {"scrapers": []})
        write(provenance, {"providers": {"demo": {"id": "demo"}}})
        write(overrides, {})
        write(hubs, {"providers": {"demo": {"direct": "https://demo.example/", "hub": "https://hub.demo.example/"}}})
        write(work / "current.json", {"id": "demo", "scope": "global", "strategy": "html_scraper", "routes": []})
        write(work / "routes" / "provider-site-structure.json", {})

        calls: list[tuple[str, str]] = []

        def relocate(published: str, base: str) -> str:
            calls.append((published, base))
            return "provider-disabled/" + Path(published).name

        with (
            patch.object(mod, "ROOT", root),
            patch.object(mod, "MANIFEST", manifest),
            patch.object(mod, "VF_MANIFEST", vf_manifest),
            patch.object(mod, "PROVENANCE", provenance),
            patch.object(mod, "OVERRIDES", overrides),
            patch.object(mod, "HUBS", hubs),
            patch.object(mod, "WORK", work),
            patch.object(
                mod.base_store,
                "persist_clean_provider_seed",
                return_value=("provider-bases/demo--base--abc.js", "basehash", False),
            ),
            patch.object(
                mod,
                "materialize_onboarding_bundle",
                return_value=("providers/demo--nuvio--new.js", "newhash", []),
            ),
            patch.object(mod, "relocate_pending_artifacts", side_effect=relocate),
            patch.object(mod.base_store, "repair_legacy_bases", return_value=None),
        ):
            mod.refresh("demo")

        return read(manifest), read(provenance), calls


disabled_manifest, disabled_provenance, disabled_calls = exercise(enabled=False)
assert disabled_calls == [("providers/demo--nuvio--new.js", "provider-bases/demo--base--abc.js")], disabled_calls
assert disabled_manifest["scrapers"][0]["filename"] == "provider-disabled/demo--nuvio--new.js", disabled_manifest
assert disabled_provenance["providers"]["demo"]["published_filename"] == "provider-disabled/demo--nuvio--new.js"
assert disabled_provenance["providers"]["demo"]["base_filename"] == "provider-bases/demo--base--abc.js"

enabled_manifest, enabled_provenance, enabled_calls = exercise(enabled=True)
assert enabled_calls == [], enabled_calls
assert enabled_manifest["scrapers"][0]["filename"] == "providers/demo--nuvio--new.js", enabled_manifest
assert enabled_provenance["providers"]["demo"]["published_filename"] == "providers/demo--nuvio--new.js"

source = (ROOT / "scripts" / "add_provider.py").read_text(encoding="utf-8")
refresh_body = source.split("def refresh(", 1)[1].split("\ndef finalize(", 1)[0]
assert 'if entry.get("enabled") is False:' in refresh_body
assert "published_relative = relocate_pending_artifacts(published_relative, base_relative)" in refresh_body

print("add provider refresh pending quarantine contract passed")
