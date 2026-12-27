#!/usr/bin/env python3
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
script_path = ROOT / "scripts" / "sync_release_versions.py"
baseline_path = ROOT / "scripts" / "release_version_baseline.py"
workflow_path = ROOT / ".github" / "workflows" / "release-finalize.yml"
workflow = workflow_path.read_text(encoding="utf-8")
script_source = script_path.read_text(encoding="utf-8")
baseline_source = baseline_path.read_text(encoding="utf-8")

# Accepted-release finalization is explicit and exact-SHA-bound. The routine
# Verify & Publish workflow must not silently bump cache/release versions before
# the native/provider validation pile has been accepted.
assert "name: CORE - Finalize Accepted Release" in workflow
assert "workflow_dispatch:" in workflow
assert "- '.github/workflows/release-finalize.yml'" in workflow
assert "expected_sha:" in workflow
assert 'test "$ACTUAL" = "${{ inputs.expected_sha }}"' in workflow
assert "python3 scripts/release_version_baseline.py" in workflow
assert "python3 scripts/sync_release_versions.py" in workflow
assert '--previous "$RUNNER_TEMP/published-manifest-baseline.json"' in workflow
assert workflow.index("python3 scripts/sync_release_versions.py") < workflow.index("python3 scripts/generate_release_hashes.py")
assert workflow.index("python3 scripts/generate_release_hashes.py") < workflow.index("python3 scripts/validate_release_integrity.py")
# Provider reapplication rewrites content-addressed filenames. Canonical Global/VF
# projections are already synchronized before stale bundles are pruned.
_first_reapply = workflow.index("python3 scripts/reapply_published_overrides.py")
_prune = workflow.index("python3 scripts/prune_unreferenced_providers.py --prune-provider-bases")
assert _first_reapply < _prune
assert "provider-v3-materialization.json providers/ provider-bases/" in workflow
# A late authority/type reconciliation is followed by one bounded reapply.
# Reapply emits canonical readable bytes, so the main finalizer must restore
# the minimizer fixed point before asking reapply --check to certify the final
# manifest/provenance bytes. This matches temp recovery and prevents the
# 2026-11-15 46-provider expanded-byte publication failure.
_type_reconcile = workflow.index("python3 scripts/reconcile_release_manifest_types.py")
_late_reapply = workflow.index("python3 scripts/reapply_published_overrides.py", _type_reconcile)
_late_minimize = workflow.index("python3 scripts/finalize_provider_v3_minimizer.py", _late_reapply)
_late_minimize_check = workflow.index("python3 scripts/finalize_provider_v3_minimizer.py --check", _late_minimize)
_late_reapply_check = workflow.index("python3 scripts/reapply_published_overrides.py --check", _late_minimize_check)
_published_minimizer_test = workflow.index("python3 tests/provider_v3_minimizer_published_test.py", _late_reapply_check)
assert _type_reconcile < _late_reapply < _late_minimize < _late_minimize_check < _late_reapply_check < _published_minimizer_test
assert "Stage provider generation locally" in workflow
assert "Unexpected path changed by provider-generation finalization" in workflow
assert "Commit final canonical release locally" in workflow
assert "Unexpected path changed by pinned release finalization" in workflow
assert "Publish accepted release atomically" in workflow
# Publication may accept subsequent evidence-only commits, but executable Core,
# provider or registry drift must reject the prior candidate before pushing.
# Pin accepted executable SHA, permit only classified non-executable changes.
publisher=workflow.split("- name: Publish accepted release atomically",1)[1]
for required in (
    'BASE_SHA="$(cat "$RUNNER_TEMP/accepted-main-sha")"',
    'git merge-base --is-ancestor "$BASE_SHA" "$CURRENT_SHA"',
    'git diff --name-status "$BASE_SHA" "$CURRENT_SHA"',
    'python3 scripts/domain_refresh_publication_drift_gate.py --drift-file "$RUNNER_TEMP/release-main-drift.txt"',
    "FIELD_RELEASE_PUBLISH_BLOCKED reason=executable_main_drift",
    "git merge --no-ff --no-edit origin/main",
    "python3 scripts/validate_release_integrity.py",
    "git push origin HEAD:main",
):
    assert required in publisher, required
assert publisher.index("domain_refresh_publication_drift_gate.py") < publisher.index("git merge --no-ff --no-edit")
assert publisher.index("git merge --no-ff --no-edit") < publisher.index("python3 scripts/generate_release_hashes.py",publisher.index("git merge --no-ff --no-edit"))
assert publisher.index("python3 scripts/generate_release_hashes.py",publisher.index("git merge --no-ff --no-edit")) < publisher.index("python3 scripts/validate_release_integrity.py",publisher.index("git merge --no-ff --no-edit"))
assert "git add FILE-HASHES.json PATCH-SHA256SUMS.txt SHA256SUMS.json" in publisher
assert "chore(release): reseal accepted evidence-only merge" in publisher
assert publisher.index("git merge --no-ff --no-edit") < publisher.index("git push origin HEAD:main")
assert "git push --force" not in publisher
assert 'ref: ${{ github.event_name == \'workflow_dispatch\' && inputs.expected_sha || github.sha }}' in workflow
assert workflow.index("Stage provider generation locally") < workflow.index("Rebuild canonical release integrity")
assert workflow.index("Rebuild canonical release integrity") < workflow.index("Commit final canonical release locally")
assert workflow.index("Commit final canonical release locally") < workflow.index("Publish accepted release atomically")
assert "git push origin HEAD:main" in workflow
assert "--first-parent" in baseline_source
assert "current_version" in baseline_source
assert "auto_accept_safe_nuvio_client_heads()" in script_source
assert 'os.environ.get("GITHUB_ACTIONS") != "true"' in script_source
assert '"--apply-safe-advance"' in script_source
assert "finalize_provider_versions" in script_source
assert "resolve_release_version" in script_source
assert "highest_historical_release" in script_source
assert "release downgrade rejected" in script_source


def write_release_fixture(root: pathlib.Path, version: str) -> None:
    (root / "vf").mkdir(exist_ok=True)
    (root / "no-anime").mkdir(exist_ok=True)
    (root / "vf-no-anime").mkdir(exist_ok=True)
    (root / "package.json").write_text(json.dumps({"version": version}))
    (root / "package-lock.json").write_text(
        json.dumps(
            {
                "name": "nuvio-provider-health-check",
                "version": version,
                "lockfileVersion": 3,
                "packages": {"": {"name": "nuvio-provider-health-check", "version": version}},
            }
        )
    )
    manifest = {"name": "NiakVIO", "version": version, "scrapers": []}
    (root / "manifest.json").write_text(json.dumps(manifest))
    (root / "vf/manifest.json").write_text(json.dumps({"name": "NiakVIO — VF uniquement", "version": version, "scrapers": []}))
    (root / "no-anime/manifest.json").write_text(json.dumps({"name": "NiakVIO — Without anime providers", "version": version, "scrapers": []}))
    (root / "vf-no-anime/manifest.json").write_text(json.dumps({"name": "NiakVIO — VF uniquement — Without anime providers", "version": version, "scrapers": []}))
    (root / "sources.json").write_text(
        json.dumps(
            {
                "manifest_version": version,
                "repository": {"manifest_version": version, "version": version},
            }
        )
    )
    (root / "provider_catalog.json").write_text(
        json.dumps(
            {
                "manifestMeta": {
                    "general": {"name": f"NiakVIO v{version}", "version": version},
                    "vf": {"name": f"NiakVIO v{version} — VF uniquement", "version": version},
                }
            }
        )
    )


with tempfile.TemporaryDirectory() as tmp:
    root = pathlib.Path(tmp)
    write_release_fixture(root, "1.0.0")
    script = script_source.replace(
        "ROOT = pathlib.Path(__file__).resolve().parents[1]",
        f"ROOT = pathlib.Path({str(root)!r})",
    )
    test_script = root / "sync.py"
    test_script.write_text(script, encoding="utf-8")
    subprocess.run([sys.executable, str(test_script), "--version", "9.8.7"], check=True)

    assert json.loads((root / "package.json").read_text())["version"] == "9.8.7"
    lock = json.loads((root / "package-lock.json").read_text())
    assert lock["version"] == "9.8.7"
    assert lock["packages"][""]["version"] == "9.8.7"
    assert json.loads((root / "manifest.json").read_text())["version"] == "9.8.7"
    assert json.loads((root / "vf/manifest.json").read_text())["version"] == "9.8.7"
    assert json.loads((root / "manifest.json").read_text())["name"] == "NiakVIO VO v9.8.7"
    assert json.loads((root / "vf/manifest.json").read_text())["name"] == "NiakVIO VF v9.8.7"
    assert json.loads((root / "no-anime/manifest.json").read_text())["name"] == "NiakVIO VO v9.8.7 — Without anime providers"
    assert json.loads((root / "vf-no-anime/manifest.json").read_text())["name"] == "NiakVIO VF v9.8.7 — Without anime providers"
    sources = json.loads((root / "sources.json").read_text())
    assert sources["manifest_version"] == "9.8.7"
    assert sources["repository"]["manifest_version"] == "9.8.7"
    assert sources["repository"]["version"] == "9.8.7"
    catalog = json.loads((root / "provider_catalog.json").read_text())
    assert catalog["manifestMeta"]["general"]["version"] == "9.8.7"
    assert catalog["manifestMeta"]["vf"]["version"] == "9.8.7"
    assert catalog["manifestMeta"]["general"]["name"] == "NiakVIO VO v9.8.7"
    assert catalog["manifestMeta"]["vf"]["name"] == "NiakVIO VF v9.8.7"
    assert "nuvio_client_compatibility" not in sources

# Provider catalogue rows must mirror the final projection generation after
# release/provider version synchronization. Global rows own the published
# artifact while canonicalSupportedTypes removes Nuvio transport aliases from
# the catalogue semantic contract.
with tempfile.TemporaryDirectory() as tmp:
    root = pathlib.Path(tmp)
    write_release_fixture(root, "1.0.0")
    manifest = {
        "name": "NiakVIO",
        "version": "1.0.0",
        "scrapers": [{
            "id": "alpha",
            "version": "1.0.2",
            "enabled": True,
            "supportedTypes": ["anime", "tv"],
            "canonicalSupportedTypes": ["anime"],
            "filename": "providers/alpha-new.js",
            "disabledPlatforms": [],
        }],
    }
    vf_manifest = {
        "name": "NiakVIO — VF uniquement",
        "version": "1.0.0",
        "scrapers": [{
            **manifest["scrapers"][0],
            "filename": "../providers/alpha-new.js",
        }],
    }
    (root / "manifest.json").write_text(json.dumps(manifest))
    (root / "vf/manifest.json").write_text(json.dumps(vf_manifest))
    catalog = json.loads((root / "provider_catalog.json").read_text())
    catalog["providers"] = [{
        "canonicalId": "alpha",
        "scraper": {
            "id": "alpha",
            "version": "1.0.1",
            "enabled": True,
            "supportedTypes": ["movie"],
            "canonicalSupportedTypes": ["movie"],
            "filename": "providers/alpha-old.js",
            "disabledPlatforms": ["android"],
        },
        "projections": {"general": True, "vf": True},
    }]
    (root / "provider_catalog.json").write_text(json.dumps(catalog))

    script = script_source.replace(
        "ROOT = pathlib.Path(__file__).resolve().parents[1]",
        f"ROOT = pathlib.Path({str(root)!r})",
    )
    test_script = root / "sync.py"
    test_script.write_text(script, encoding="utf-8")
    subprocess.run([sys.executable, str(test_script), "--version", "1.0.0"], check=True)

    synced = json.loads((root / "provider_catalog.json").read_text())
    scraper = synced["providers"][0]["scraper"]
    assert scraper["version"] == "1.0.2"
    assert scraper["filename"] == "providers/alpha-new.js"
    assert scraper["supportedTypes"] == ["anime"]
    assert "canonicalSupportedTypes" not in scraper
    assert scraper["disabledPlatforms"] == []


# Regression lock for the real failure mode that occurred during the main
# consolidation: a previously published 5.21.39 must never become 5.21.37.
with tempfile.TemporaryDirectory() as tmp:
    root = pathlib.Path(tmp)
    write_release_fixture(root, "5.21.39")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "NiakVIO Test"], cwd=root, check=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "commit", "-qm", "published 5.21.39"], cwd=root, check=True)

    write_release_fixture(root, "5.21.37")
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "commit", "-qm", "regressed merge bytes"], cwd=root, check=True)

    script = script_source.replace(
        "ROOT = pathlib.Path(__file__).resolve().parents[1]",
        f"ROOT = pathlib.Path({str(root)!r})",
    )
    test_script = root / "sync.py"
    test_script.write_text(script, encoding="utf-8")

    rejected = subprocess.run(
        [sys.executable, str(test_script), "--version", "5.21.38"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert rejected.returncode != 0
    assert "historical_floor=5.21.39" in (rejected.stdout + rejected.stderr)

    previous = root / "previous.json"
    previous.write_text(json.dumps({"name": "NiakVIO", "version": "5.21.37", "scrapers": []}))
    current = json.loads((root / "manifest.json").read_text())
    current["description"] = "new provider generation"
    (root / "manifest.json").write_text(json.dumps(current))
    subprocess.run(
        [sys.executable, str(test_script), "--manifest", "manifest.json", "--previous", str(previous)],
        check=True,
    )
    assert json.loads((root / "manifest.json").read_text())["version"] == "5.21.40"
    assert json.loads((root / "package.json").read_text())["version"] == "5.21.40"
    assert json.loads((root / "vf/manifest.json").read_text())["version"] == "5.21.40"
    assert json.loads((root / "manifest.json").read_text())["name"] == "NiakVIO VO v5.21.40"

print("release version synchronization test passed")
