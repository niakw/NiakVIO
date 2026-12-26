#!/usr/bin/env python3
"""Lab-revealed login providers must be archived immediately, never left pending."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import manage_provider_lifecycle as lifecycle
import provider_base_store

spec = importlib.util.spec_from_file_location("add_provider_lab_archive", ROOT / "scripts" / "add_provider.py")
assert spec and spec.loader
add_provider = importlib.util.module_from_spec(spec)
spec.loader.exec_module(add_provider)


def write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


with tempfile.TemporaryDirectory(prefix="niakvio-lab-login-archive-") as folder:
    root = Path(folder)
    work = root / ".provider-onboarding"
    work.mkdir(parents=True)
    manifest = root / "manifest.json"
    vf_manifest = root / "vf" / "manifest.json"
    overrides = root / "provider-overrides.json"
    provenance = root / "PROVENANCE.json"
    hubs = root / "provider-hubs.json"
    type_policy = root / "provider-type-policy.json"
    catalog = root / "provider_catalog.json"
    static = root / "automation" / "provider-v3-static-knowledge.json"
    materialization = root / "provider-v3-materialization.json"
    lifecycle_path = root / "automation" / "provider-disabled-lifecycle.json"
    report_path = root / "lab-report.json"

    demo_asset = root / "providers" / "demo--nuvio--aaaaaaaaaaaaaaaa.js"
    demo_base = root / "provider-bases" / "demo--base--1111111111111111.js"
    login_asset = root / "provider-disabled" / "loginlab--nuvio--bbbbbbbbbbbbbbbb.js"
    login_base = root / "provider-disabled" / "provider-bases" / "loginlab--base--2222222222222222.js"
    for path, payload in (
        (demo_asset, b"/* demo provider */\n"),
        (demo_base, b"/* demo base */\n"),
        (login_asset, b"/* login provider */\n"),
        (login_base, b"/* login base */\n"),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)

    demo = {
        "id": "demo", "name": "Demo", "enabled": True,
        "filename": "providers/demo--nuvio--aaaaaaaaaaaaaaaa.js",
        "supportedTypes": ["movie"], "contentLanguage": ["en"], "formats": ["m3u8"],
    }
    login = {
        "id": "loginlab", "name": "Login Lab", "enabled": False,
        "filename": "provider-disabled/loginlab--nuvio--bbbbbbbbbbbbbbbb.js",
        "supportedTypes": ["movie"], "contentLanguage": ["en"], "formats": ["m3u8"],
    }
    write(manifest, {"scrapers": [demo, login]})
    write(vf_manifest, {"scrapers": [demo]})
    write(root / "no-anime" / "manifest.json", {"scrapers": [demo]})
    write(root / "vf-no-anime" / "manifest.json", {"scrapers": [demo]})
    write(catalog, {
        "schemaVersion": 2,
        "sourceOfTruth": True,
        "policy": {"committedProviderNameCount": 2, "committedProviderLogoCount": 0},
        "manifestOrder": {"general": ["demo", "loginlab"], "vf": ["demo"]},
        "providers": [
            {"canonicalId": "demo", "scraper": demo, "projections": {"general": True, "vf": True}},
            {"canonicalId": "loginlab", "scraper": login, "projections": {"general": True, "vf": False}},
        ],
    })
    write(static, {
        "schemaVersion": 1, "providerCount": 2,
        "providers": {"demo": {}, "loginlab": {}},
        "contractRecognition": {"providerCount": 2},
    })
    demo_sha = hashlib.sha256(demo_asset.read_bytes()).hexdigest()
    write(materialization, {
        "schemaVersion": 1, "generation": "", "providerCount": 1,
        "activeProviderIdentityCount": 1, "expectedProviderCount": 1,
        "providers": [{"provider": "demo", "file": "providers/demo--nuvio--aaaaaaaaaaaaaaaa.js", "sha256": demo_sha}],
        "publication": {},
    })
    write(provenance, {
        "providers": {
            "demo": {
                "id": "demo",
                "base_filename": "provider-bases/demo--base--1111111111111111.js",
                "base_sha256": hashlib.sha256(demo_base.read_bytes()).hexdigest(),
                "clean_reconstruction_verified": False,
                "clean_reconstruction_required": False,
                "activation_mode": "onboarding_quick_live_unverified",
                "activation_eligible": True,
            },
            "loginlab": {
                "id": "loginlab",
                "base_filename": "provider-bases/loginlab--base--2222222222222222.js",
                "base_sha256": hashlib.sha256(login_base.read_bytes()).hexdigest(),
                "clean_reconstruction_verified": False,
                "clean_reconstruction_required": False,
                "activation_mode": "onboarding_pending_learning",
                "activation_eligible": False,
            },
        },
        "provider_base_store": {},
    })
    write(overrides, {
        "provider_patches": {"loginlab": {"notes": [], "manifest_overrides": {"enabled": False}}},
        "provider_capabilities": {"loginlab": {"validation": "onboarding_pending_learning"}},
        "official_domain_hubs": {},
    })
    write(hubs, {"providers": {"loginlab": {"id": "loginlab", "manifest_status": "Onboarding"}}})
    write(type_policy, {"schema_version": 1, "providers": {"loginlab": {"supportedTypes": ["movie"]}}})
    write(lifecycle_path, {
        "schemaVersion": 1, "authority": "provider-disabled-lifecycle-v1",
        "retentionDays": 7, "disabled": {}, "archived": {},
    })
    write(work / "current.json", {"id": "loginlab", "scope": "global", "strategy": "html_scraper"})
    write(report_path, {
        "clients": ["tv", "desktop", "mobile"],
        "providers": [{
            "id": "loginlab",
            "clients": {"tv": {"verdict": "runtime_error", "blocker": "requires_operator_credentials_or_login"}},
        }],
        "policy": {"safety_blocking_pass": True},
    })

    patches = [
        patch.object(add_provider, "WORK", work),
        patch.object(add_provider, "MANIFEST", manifest),
        patch.object(add_provider, "VF_MANIFEST", vf_manifest),
        patch.object(add_provider, "OVERRIDES", overrides),
        patch.object(add_provider, "PROVENANCE", provenance),
        patch.object(add_provider, "HUBS", hubs),
        patch.object(add_provider, "TYPE_POLICY", type_policy),
        patch.object(add_provider, "ROOT", root),
        patch.object(lifecycle, "ROOT", root),
        patch.object(lifecycle, "ACTIVE_DIR", root / "providers"),
        patch.object(lifecycle, "DISABLED_DIR", root / "provider-disabled"),
        patch.object(lifecycle, "ACTIVE_BASE_DIR", root / "provider-bases"),
        patch.object(lifecycle, "DISABLED_BASE_DIR", root / "provider-disabled" / "provider-bases"),
        patch.object(lifecycle, "ARCHIVE_DIR", root / "provider-old"),
        patch.object(lifecycle, "ARCHIVE_PROVIDER_DIR", root / "provider-old" / "providers"),
        patch.object(lifecycle, "ARCHIVE_BASE_DIR", root / "provider-old" / "provider-bases"),
        patch.object(lifecycle, "STATE_PATH", lifecycle_path),
        patch.object(lifecycle, "STATIC_KNOWLEDGE_PATH", static),
        patch.object(lifecycle, "MATERIALIZATION_PATH", materialization),
        patch.object(lifecycle, "PROVENANCE_PATH", provenance),
        patch.object(lifecycle, "ROOT_MANIFEST", manifest),
        patch.object(lifecycle, "PROJECTION_MANIFESTS", (
            vf_manifest,
            root / "no-anime" / "manifest.json",
            root / "vf-no-anime" / "manifest.json",
        )),
        patch.object(provider_base_store, "ROOT", root),
        patch.object(provider_base_store, "BASES", root / "provider-bases"),
    ]
    for item in patches:
        item.start()
    try:
        assert add_provider.finalize("loginlab", report_path) is False
        # Second finalize after the provider disappeared must be idempotent.
        assert add_provider.finalize("loginlab", report_path) is False
    finally:
        for item in reversed(patches):
            item.stop()

    rows = json.loads(manifest.read_text(encoding="utf-8"))["scrapers"]
    assert [row["id"] for row in rows] == ["demo"], rows
    assert "loginlab" not in [
        row.get("id") for row in json.loads(vf_manifest.read_text(encoding="utf-8"))["scrapers"]
    ]
    state = json.loads(lifecycle_path.read_text(encoding="utf-8"))
    archived = state["archived"]["loginlab"]
    assert archived["reason"] == "disabled_requires_operator_credentials", archived
    assert archived["state"] == "archived-provider-old", archived
    assert archived["archivedAt"] == archived["disabledAt"], archived
    assert "loginlab" not in state["disabled"], state
    assert (root / "provider-old" / "providers" / login_asset.name).read_bytes() == b"/* login provider */\n"
    assert (root / "provider-old" / "provider-bases" / login_base.name).read_bytes() == b"/* login base */\n"
    assert not login_asset.exists() and not login_base.exists()
    assert not list((root / "provider-disabled").glob("loginlab*"))
    prov = json.loads(provenance.read_text(encoding="utf-8"))["providers"]["loginlab"]
    assert prov["activation_mode"] == "disabled_requires_operator_credentials"
    assert prov["activation_eligible"] is False
    assert prov["check_status"] == "disabled_requires_operator_credentials"
    assert prov["activation_blockers"] == ["requires_operator_credentials_or_login"]
    assert prov["onboarding_quick_lab"]["credential_blocker"]
    ov = json.loads(overrides.read_text(encoding="utf-8"))
    assert ov["provider_capabilities"]["loginlab"]["validation"] == "disabled_requires_operator_credentials"
    assert ov["provider_patches"]["loginlab"]["manifest_overrides"]["enabled"] is False
    assert add_provider.CREDENTIAL_ARCHIVE_NOTE in ov["provider_patches"]["loginlab"]["notes"]
    assert json.loads(hubs.read_text(encoding="utf-8"))["providers"]["loginlab"]["manifest_status"] == "Archivé"
    assert "loginlab" not in json.loads(type_policy.read_text(encoding="utf-8"))["providers"]
    cat = json.loads(catalog.read_text(encoding="utf-8"))
    assert [row["canonicalId"] for row in cat["providers"]] == ["demo"]
    assert cat["manifestOrder"]["general"] == ["demo"]
    assert "loginlab" not in json.loads(static.read_text(encoding="utf-8"))["providers"]
    assert "loginlab" not in [row["provider"] for row in json.loads(materialization.read_text(encoding="utf-8"))["providers"]]

print("Provider onboarding Lab login archive contract passed")
