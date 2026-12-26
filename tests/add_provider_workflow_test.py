#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADD = (ROOT / ".github/workflows/add-provider.yml").read_text(encoding="utf-8")
BRANDING = (ROOT / ".github/workflows/provider-branding-assets.yml").read_text(encoding="utf-8")
SCRIPT = (ROOT / "scripts/add_provider.py").read_text(encoding="utf-8")

for token in ("provider_id:", "hub:", "direct:", "telegram:", "api:", "search_queries:", "routes:", "types:", "scope:", "replace_existing:"):
    assert token in ADD, token

dispatch_inputs = ADD.split("permissions:", 1)[0]
assert "logo_url:" not in dispatch_inputs
assert "emoji:" not in dispatch_inputs
assert "logo_url = normalized_url" not in SCRIPT
assert 'request.get("emoji")' not in SCRIPT
assert 'request.get("replace_existing")' in SCRIPT
assert 'inputs.scope' in ADD
assert 'INPUT_SCOPE' in ADD
assert '"scope": os.environ["INPUT_SCOPE"]' in ADD
assert "provider already exists" in SCRIPT
assert "and not replace_existing" in SCRIPT
stage_body = SCRIPT.split("def stage(", 1)[1].split("\ndef refresh(", 1)[0]
assert stage_body.index("manifest = load_json(MANIFEST, {})") < stage_body.index("description = str(")
assert "existing_entry = staged_existing_entry(" in stage_body
assert 'target_manifest = vf_manifest if scope == "france" else manifest' in stage_body

assert "Delegate automatic defaults to Provider branding assets engine" in ADD
assert "Put pending provider bundle at its minimizer fixed point" in ADD
assert "finalize_staged_pending_bundle(" in ADD
assert ADD.index("Resolve hub, direct") < ADD.index("Put pending provider bundle at its minimizer fixed point") < ADD.index("Delegate automatic defaults to Provider branding assets engine")
assert "scripts/provider_branding_assets.py" in ADD
assert "--logo-url" not in ADD
assert "--emoji" not in ADD
assert "logo_url:" in BRANDING
assert "emoji:" in BRANDING
assert "--logo-url" in BRANDING
assert "--emoji" in BRANDING

for full_lab in (
    "native-tv-route-reader.yml",
    "native-mobile-android-reader.yml",
    "native-mobile-ios-reader.yml",
    "native-desktop-reader-acceptance.yml",
):
    assert full_lab not in ADD, full_lab
assert "Run bounded onboarding Lab on first declared type" in ADD
assert "Verify exact rebuilt provider on first declared type" in ADD
assert "Rebuild publication after exact verification" in ADD
assert ADD.count("nuvio_client_lab.cjs") >= 2
assert ADD.index("Rebuild exact publication after activation decision") < ADD.index("Verify exact rebuilt provider on first declared type")
assert ADD.index("Verify exact rebuilt provider on first declared type") < ADD.index("Rebuild publication after exact verification")
assert ADD.index("Rebuild publication after exact verification") < ADD.index("Validate onboarding contracts")
# Onboarding must reach the proof-bound minimizer/publication fixed point and
# reconcile durable static authority before packaging a pending or active row.
for token in (
    "finalize_provider_v3_minimizer.py --check",
    "reconcile_provider_static_authority.py --apply",
    "reapply_published_overrides.py --check",
):
    assert token in ADD, token
assert "sync_release_versions.py" in ADD
assert "--previous /tmp/provider-manifest-baseline.json" in ADD
assert "--previous-vf /tmp/provider-vf-manifest-baseline.json" in ADD
assert "generate_release_hashes.py" in ADD
assert "validate_release_integrity.py" in ADD
assert ADD.index("sync_release_versions.py") < ADD.index("Require unrelated active bytes unchanged")
packaging = ADD.split("Package validated provider transaction", 1)[1]
for token in (
    "provider-disabled",
    "provider-old",
    "automation/provider-disabled-lifecycle.json",
    "provider-v3-materialization.json",
    "automation/provider-v3-static-knowledge.json",
    "provider-domain-history.json",
    "nuvio-client-id-state.json",
    "provider-version-floors.json",
    "FILE-HASHES.json",
    "PATCH-SHA256SUMS.txt",
    "SHA256SUMS.json",
):
    assert token in packaging, token
assert "group: nuvio-provider-onboarding-stage-main" in ADD
assert "group: niakvio-add-provider-publication-main" in ADD
assert "Package validated provider transaction" in ADD
assert "Download validated provider transaction" in ADD
assert "git diff --cached --binary --full-index" in ADD
assert "git apply --3way --index" in ADD
assert "verify_unrelated_active_provider_bytes.py" in ADD
assert ADD.index("Capture unrelated active exact-byte baseline") < ADD.index("Stage clean NiakVIO ProviderBase")
assert ADD.index("Rebuild publication after exact verification") < ADD.index("Require unrelated active bytes unchanged")
# ProviderBase is derived automatically by NiakVIO onboarding. A provider may
# never enter catalogue staging with a manually-authored/missing base prerequisite.
assert "Stage clean NiakVIO ProviderBase and structured route knowledge" in ADD
assert "python scripts/add_provider.py stage --request" in ADD
assert "base_store.persist_clean_provider_seed(" in SCRIPT
assert '"require_identity_match": True' in SCRIPT
assert "materialize_onboarding_bundle(" in SCRIPT
assert stage_body.index("base_store.persist_clean_provider_seed(") < stage_body.index("materialize_onboarding_bundle(")
assert '"clean_reconstruction_required": False' in SCRIPT
assert '"clean_reconstruction_verified": True' in SCRIPT

refresh_body = SCRIPT.split("def refresh(", 1)[1].split("\ndef finalize(", 1)[0]
assert 'scope = normalized_scope(current.get("scope") or "global")' in refresh_body
assert 'target_manifest_path = VF_MANIFEST if scope == "france" else MANIFEST' in refresh_body
assert '"../" + published_relative if scope == "france" else published_relative' in refresh_body
assert 'write_json(target_manifest_path, manifest)' in refresh_body

finalize_body = SCRIPT.split("def finalize(", 1)[1].split("\ndef main()", 1)[0]
assert 'scope = normalized_scope(current.get("scope") or "global")' in finalize_body
assert 'target_manifest_path = VF_MANIFEST if scope == "france" else MANIFEST' in finalize_body
assert 'prov["check_status"] = "live_unverified" if active else "pending_learning"' in finalize_body
assert 'prov["strict_activation_eligible"] = False' in finalize_body
assert 'prov["runtime_evidence_eligible"] = False' in finalize_body
assert '"onboarding_quick_live_unverified" if active' in finalize_body
assert '["live_native_validation_pending"]' in finalize_body
assert '"full_ok_claimed": False' in finalize_body
assert 'int((clients.get(client) or {}).get("identity_match_count") or 0) > 0' in finalize_body

assert "site_structure_knowledge()" in SCRIPT
assert "VOLATILE_ROUTE_QUERY_KEYS" in SCRIPT
assert 'report.get("runtime_routes")' in SCRIPT
assert '"runtime_api_patterns"' in SCRIPT
assert '"discovered_routes"' in SCRIPT
assert '"routes": routes' in SCRIPT
PROBE = (ROOT / "scripts/probe_provider_site_structure.py").read_text(encoding="utf-8")
assert "useful_absolute_urls" in PROBE
assert '"image.tmdb.org"' in PROBE
assert "TMDB_HINT" not in PROBE

print("add provider workflow contract passed: routing=full-auto branding=dedicated full_native_labs=false")

add_provider_source=(ROOT/"scripts/add_provider.py").read_text(encoding="utf-8")
assert 'patch.setdefault("manifest_overrides", {})["enabled"] = active' not in add_provider_source
assert "second enabled=true override" in add_provider_source
assert 'manifest_overrides.pop("enabled", None)' in add_provider_source
assert 'manifest_overrides["enabled"] = False' in add_provider_source
