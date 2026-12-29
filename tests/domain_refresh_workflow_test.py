#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "domain-refresh.yml"
TRANSACTION = ROOT / "scripts" / "domain_refresh_transaction_v2.py"
VALIDATOR = ROOT / "scripts" / "validate_release_integrity.py"

text = WORKFLOW.read_text(encoding="utf-8")
source = TRANSACTION.read_text(encoding="utf-8")
validator = VALIDATOR.read_text(encoding="utf-8")

assert text.startswith("name: CORE - Domain Refresh")
assert "23 3 * * *" in text
workflow_lines = text.splitlines()
schedule_indexes = [index for index, line in enumerate(workflow_lines) if line == "  schedule:"]
assert len(schedule_indexes) == 1, "Domain Refresh must have exactly one schedule block"
schedule_entries = []
for line in workflow_lines[schedule_indexes[0] + 1:]:
    if line.startswith("    "):
        schedule_entries.append(line.strip())
    else:
        break
assert schedule_entries == ["- cron: '23 3 * * *'"], "Domain Refresh must run exactly once per day"
assert "contents: write" in text
assert "target_providers:" in text
assert "TARGET_PROVIDERS:" in text
assert '--providers "$TARGET_PROVIDERS"' in text
assert 'args+=(--provider "$provider")' in text
assert "bulk-guard:" in text
assert "Defer domain mutation during bulk onboarding" in text
assert '"provider: bulk stage "*|"provider: bulk activate "*' in text
assert "needs: bulk-guard" in text
assert "if: needs.bulk-guard.outputs.run == 'true'" in text
assert "github.event.head_commit.message" not in text, "bulk guard must not depend on fragile job-level event expression parsing"
assert "scripts/domain_refresh_priority_wrapper.py" in text
assert "--apply" in text
assert "provider-hubs.json" in text
assert "published-manifest-baseline.json" in text

sanitize_start = text.index("- name: Sanitize stale registry constructors before resolution")
resolve_start = text.index("- name: Resolve and publish authoritative hub terminal DATA", sanitize_start)
sanitize_block = text[sanitize_start:resolve_start]
assert 'cp provider-hubs.json "$RUNNER_TEMP/provider-hubs.before.json"' in sanitize_block
assert 'cp provider-domain-history.json "$RUNNER_TEMP/provider-domain-history.before.json"' in sanitize_block
assert "sanitizer-only registry cleanup" in sanitize_block
assert "python scripts/generate_language_manifests.py" in text
assert "python scripts/sync_release_versions.py" in text
assert '--previous "$RUNNER_TEMP/published-manifest-baseline.json"' in text
assert "python tests/release_auto_bump_test.py" in text
assert "python scripts/native_manifest_projection.py write-active-union" in text
assert '--output "$RUNNER_TEMP/domain-observation-manifest.json"' in text
assert '--manifest "$RUNNER_TEMP/domain-observation-manifest.json"' in text
assert "python scripts/generate_release_hashes.py" in text
assert "python scripts/validate_release_integrity.py" in text
assert 'git rev-parse HEAD > "$RUNNER_TEMP/domain-base-sha"' in text
assert "ref: ${{ github.event_name == 'push' && github.sha || 'main' }}" in text, "triggered Domain Refresh must execute the exact triggering source SHA"
assert 'PROVIDER_SHA="$(git rev-parse HEAD)"' in text
assert 'BASE_SHA="$(cat "$RUNNER_TEMP/domain-base-sha")"' in text
assert text.count("NUVIO_SKIP_CLIENT_UPSTREAM_GUARD: '1'") == 1, "Domain Refresh may scope the client-head bypass only to its domain-only release projection step"
domain_release_step = text.index("- name: Reproject canonical manifests and validate release")
domain_publish_step = text.index("- name: Publish authoritative domain transaction", domain_release_step)
domain_release_block = text[domain_release_step:domain_publish_step]
assert "NUVIO_SKIP_CLIENT_UPSTREAM_GUARD: '1'" in domain_release_block
assert "python scripts/sync_release_versions.py" in domain_release_block
assert "NUVIO_SKIP_CLIENT_UPSTREAM_GUARD" not in text[:domain_release_step]

assert "NUVIO_SKIP_ACTIVATION_PRESERVATION: '1'" not in text, "Domain Refresh is address authority and must preserve catalogue activation"
assert 'os.environ.get("NUVIO_SKIP_ACTIVATION_PRESERVATION") != "1"' in validator
assert "FIELD_RELEASE_INTEGRITY activation_preservation=skipped owner=domain_refresh" in validator
assert "provider_dns_preflight.mjs" in text
assert "- 'scripts/provider_dns_preflight.mjs'" in text
assert "- 'tests/dns_preflight.test.mjs'" in text
assert "node tests/dns_preflight.test.mjs" in text
assert 'print(lines[0] if lines else "")' in text
assert 'splitlines()[0]' not in text
assert "python scripts/audit_provider_v3_static.py --domain-only" in text
assert "gh workflow run sync.yml --ref main -f mode=quick || echo \"FIELD_DOMAIN_POST_PUBLISH_DISPATCH_WARN workflow=sync\"" in text
assert "gh workflow run provider-disabled-lifecycle.yml --ref main || echo \"FIELD_DOMAIN_POST_PUBLISH_DISPATCH_WARN workflow=provider-disabled-lifecycle\"" in text
assert text.count("python scripts/audit_provider_v3_static.py --domain-only") == 2
assert text.count("python scripts/audit_provider_v3_static.py\n") == 1, "full static audit must run exactly once after targeted reconciliation"
assert "continue-on-error: true" in text, "DNS/HTTP observation must not gate hub address authority"
assert "authoritative_hub_domain_refresh_test.py" in text
assert "provider_v3_workflow_ownership_test.py" in text
assert "git diff --exit-code -- scripts/provider_patches provider-bases provider-type-policy.json" in text
assert "update_provider_v3_domain_config.py" not in text, "partial officialSite-only updater must not own Domain Refresh"
assert "validate_domain_refresh_scope.py" not in text, "old official_site-only scope validator is obsolete"
assert "materialize_provider_v3_all.py" not in text, "domain changes must not rematerialize/rewrite the global Core"
assert "materialize_provider_v3_one.py" in text, "reconciled provider DATA must be rematerialized incrementally before publication"
assert "reconcile_targeted_provider_publication.py" in text, "incremental rematerialization must update manifest/materialization/provenance fixed point"
assert "FIELD_DOMAIN_TARGETED_REMATERIALIZE" in text
assert "if ids:" in text
assert "print('\\n'.join(ids))" in text
assert "project_domain_owned_provider_legos" in source
reconcile_step=text.index("- name: Reconcile provider-owned domain metadata")
validate_step=text.index("- name: Validate domain-only Provider v3 mutation")
reconcile_block=text[reconcile_step:validate_step]
assert reconcile_block.index("reconcile_provider_domain_metadata.py") < reconcile_block.index("materialize_provider_v3_one.py"), reconcile_block
assert reconcile_block.index("reconcile=(python scripts/reconcile_targeted_provider_publication.py)") < reconcile_block.index("materialize_provider_v3_one.py"), reconcile_block
assert reconcile_block.index("materialize_provider_v3_one.py") < reconcile_block.index('"${reconcile[@]}"'), reconcile_block
assert reconcile_block.index('"${reconcile[@]}"') < reconcile_block.index("python scripts/audit_provider_v3_static.py"), reconcile_block
assert reconcile_block.count("python scripts/audit_provider_v3_static.py\n") == 1, reconcile_block
assert reconcile_block.index("python scripts/finalize_provider_v3_minimizer.py --check") < reconcile_block.index("python scripts/reindex_provider_publication_fingerprints.py"), reconcile_block
assert reconcile_block.index("python scripts/reindex_provider_publication_fingerprints.py") < reconcile_block.index("python scripts/reapply_published_overrides.py --check"), reconcile_block
assert reconcile_block.index("python scripts/reapply_published_overrides.py --check") < reconcile_block.index("python scripts/detect_provider_projection_drift.py"), reconcile_block
assert reconcile_block.index("python scripts/detect_provider_projection_drift.py") < reconcile_block.index("python scripts/audit_provider_v3_static.py"), reconcile_block
assert "FIELD_DOMAIN_PROVIDER_PUBLICATION_FIXED_POINT providers=0" in reconcile_block

assert "provider_domain_runtime_projection_drift_ids" in source
assert '"runtime_projection_drift"' in source
for forbidden in (
    "run_adaptive_deep_repair.py",
    "run_adaptive_quick_repair.py",
    "run_provider_repair_pipeline_v6.py",
    "promote_candidates.py",
    "promote_refresh_candidates.py",
):
    assert forbidden not in text, f"Domain Refresh must never invoke Repair: {forbidden}"

commit_lines = [line.strip() for line in text.splitlines() if "git commit -m " in line]
assert len(commit_lines) == 2, commit_lines
assert "chore(domains): stage Provider v3 domain generation" in commit_lines[0]
assert "chore(domains): finalize Provider v3 domain transaction" in commit_lines[1]
assert "push origin HEAD:main" in text
assert text.count("push origin HEAD:main") == 1, "Domain Refresh must expose only one remote publication point"
assert "gh workflow run sync.yml --ref main -f mode=quick" in text
assert text.count("gh workflow run provider-disabled-lifecycle.yml --ref main") == 1

for required in (
    "provider-hubs-authoritative-terminal",
    "sync_registry_terminal",
    "sync_patch_domain_authority",
    "rebuild_provider_configs",
    "provider_domain_projection_drift_ids",
    "has_domain_refresh_source",
    '"projection_drift"',
    "DOMAIN_REFRESH_CURRENT_SCOPE_PROJECTION_DRIFT_V1",
    "DOMAIN_CONFIG_DATA_OWNERSHIP_V1",
    "replace_provider_fix",
    "project_domain_owned_provider_legos",
    "provider_domain_runtime_projection_drift_ids",
    "domain refresh changed bytes beyond CONFIG + authorized provider host projection",
    '"core_mutation": False',
):
    assert required in source, required

# The transaction is normally executed as scripts/domain_refresh_transaction_v2.py,
# which naturally places scripts/ on sys.path. Import-based contract tests must
# reproduce that module search path explicitly rather than depending on cwd.
scripts_dir = str(ROOT / "scripts")
if scripts_dir not in sys.path:
    sys.path.insert(0, scripts_dir)
spec = importlib.util.spec_from_file_location("domain_refresh_transaction_v2", TRANSACTION)
assert spec is not None and spec.loader is not None
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

# Domain Refresh executes against the same active Global+France authority as
# materialization/native acceptance. France-only rows stay catalogue-owned and
# must never be copied into manifest.json merely to make Domain Refresh work.
from current_provider_scope import projection_active_provider_ids
domain_manifest, domain_catalog, domain_publication = module.active_publication_documents()
assert set(domain_publication) == set(projection_active_provider_ids())
global_ids = {
    module.canonical(row.get("id"))
    for row in domain_manifest.get("scrapers") or []
    if isinstance(row, dict) and module.canonical(row.get("id"))
}
france_only_active = {
    provider_id
    for provider_id, (_row, authority) in domain_publication.items()
    if authority == "france-only-catalog"
}
assert france_only_active, "Domain Refresh must retain active France-only identities"
assert france_only_active.isdisjoint(global_ids), france_only_active & global_ids
assert all(
    str(row.get("filename") or "").startswith("providers/")
    for provider_id, (row, authority) in domain_publication.items()
    if authority == "france-only-catalog"
), "France-only canonical catalogue filenames must remain repository-relative"

source_scope = source
assert "projection_active_provider_ids" in source_scope
assert "runtime_visible_provider_ids" not in source_scope
assert "CURRENT_PROVIDER_COUNT" not in source_scope
assert re.search(r"(?<!projection_)\\bactive_provider_ids\\(\\)", source_scope) is None
assert 'write(CATALOG_PATH, catalog)' in source_scope

# Regression 0: domain projection may update an explicit old->current host inside
# provider-owned runtime Lego, while leaving Core and unrelated provider bytes
# exactly unchanged.
from provider_patch_blocks import render_managed_fix
synthetic = "\n".join([
    render_managed_fix(
        "PROVIDER.DEMO.CONFIG.V1",
        'const NIAKVIO_PROVIDER_MODEL={};',
        data={"providerId": "demo"},
    ),
    render_managed_fix(
        "PROVIDER.DEMO.RUNTIME.V1",
        'const SITE="https://old.example/path?q=1";',
        data={"runtimeFamily": "demo"},
    ),
    "/* NUVIO_GLOBAL_CORE_START_BOUNDARY_V1 */",
    render_managed_fix(
        "CORE.DEMO.TEST.V1",
        'const CORE_SITE="https://old.example/must-stay";',
        data={"scope": "core"},
    ),
])
projected, projected_fixes = module.project_domain_owned_provider_legos(
    synthetic,
    "demo",
    "PROVIDER.DEMO.CONFIG.V1",
    {
        "official_site": "https://new.example",
        "runtime_domain_replacements": {"old.example": "new.example"},
        "domain_substitutions": {"old.example": "new.example"},
    },
)
assert projected_fixes == ["PROVIDER.DEMO.RUNTIME.V1"], projected_fixes
projected_urls = {
    (
        parsed.scheme.casefold(),
        (parsed.hostname or "").casefold(),
        parsed.path,
        parsed.query,
    )
    for value in re.findall(r"https?://[^\s\\\"'<>]+", projected)
    for parsed in (urlparse(value),)
}
assert ("https", "new.example", "/path", "q=1") in projected_urls, projected_urls
assert ("https", "old.example", "/must-stay", "") in projected_urls, projected_urls
assert module._strip_domain_owned_blocks(
    synthetic,
    ["PROVIDER.DEMO.CONFIG.V1", "PROVIDER.DEMO.RUNTIME.V1"],
) == module._strip_domain_owned_blocks(
    projected,
    ["PROVIDER.DEMO.CONFIG.V1", "PROVIDER.DEMO.RUNTIME.V1"],
)

# Historical pre-managed runtime is also domain-projectable, but only before the
# Core boundary. This is the exact AnimeVOSTFR split-brain shape found in main.
raw_synthetic = (
    synthetic.replace(
        render_managed_fix(
            "PROVIDER.DEMO.RUNTIME.V1",
            'const SITE="https://old.example/path?q=1";',
            data={"runtimeFamily": "demo"},
        ),
        'const NIAKVIO_PROVIDER_RUNTIME_LEGO_V1={"base":"https://old.example"};\n',
    )
)
raw_projected, raw_scopes = module.project_domain_owned_provider_legos(
    raw_synthetic,
    "demo",
    "PROVIDER.DEMO.CONFIG.V1",
    {
        "official_site": "https://new.example",
        "runtime_domain_replacements": {"old.example": "new.example"},
    },
)
assert "PROVIDER.DEMO.RAW.DOMAIN" in raw_scopes, raw_scopes
raw_projected_urls = {
    (
        parsed.scheme.casefold(),
        (parsed.hostname or "").casefold(),
        parsed.path,
        parsed.query,
    )
    for value in re.findall(r"https?://[^\s\\\"'<>]+", raw_projected)
    for parsed in (urlparse(value),)
}
assert ("https", "new.example", "", "") in raw_projected_urls, raw_projected_urls
assert ("https", "old.example", "/must-stay", "") in raw_projected_urls, raw_projected_urls

# Real-catalogue regression: the old AnimeVOSTFR redirect seed may remain inside
# CONFIG as substitution history, but executable provider bytes before Core must
# use the current root after Domain Refresh projection.
manifest_now = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
anime_row = next((
    row for row in manifest_now.get("scrapers") or []
    if isinstance(row, dict) and str(row.get("id") or "").casefold() == "animevostfr"
), None)
if anime_row is None:
    print("DOMAIN_REFRESH_ANIMEVOSTFR_ARCHIVED_SKIPPED")
else:
    anime_text = (ROOT / str(anime_row["filename"])).read_text(encoding="utf-8")
    anime_config = module._config_fix_id(anime_text, "animevostfr")
    anime_boundary = "/* NUVIO_GLOBAL_CORE_START_BOUNDARY_V1 */"
    assert anime_text.count(anime_boundary) == 1, anime_row
    anime_provider_region = anime_text[:anime_text.index(anime_boundary)]
    anime_provider_without_config = module.strip_managed_fix(anime_provider_region, anime_config)
    anime_provider_hosts = {
        (urlparse(value).hostname or "").casefold()
        for value in re.findall(r"https?://[^\s\\\"'<>]+", anime_provider_without_config)
    }
    assert "v2.animevostfr.org" not in anime_provider_hosts, anime_row
    assert "animevostfr.org" in anime_provider_hosts, anime_row

# Regression 1: stale embedded official_domain_hubs must not shadow provider-hubs.json.
legacy_config = {
    "official_domain_hubs": {
        "frenchstream": {
            "hub": "https://legacy.invalid/",
            "resolver": "redirect",
            "sources": [{"type": "redirect", "url": "https://legacy.invalid/", "priority": 999}],
        }
    },
    "provider_patches": {},
}
merged = module._authoritative_hub_configs(legacy_config)
french = merged["frenchstream"]
current_registry = json.loads((ROOT / "provider-hubs.json").read_text(encoding="utf-8"))
current_french = current_registry["providers"]["frenchstream"]
current_french_host = module.resolver.host(current_french["direct"])
assert not french.get("hub"), french
assert module.resolver.host(french["direct_fallback"]) == current_french_host, french
assert current_french_host in {
    module.resolver.host(url) for url in french.get("direct_candidates") or []
}, french
assert "fstream.top" in french.get("blocked_hosts", []), french
assert all(row.get("url") != "https://legacy.invalid/" for row in french.get("sources") or []), french
assert any(
    row.get("type") == "hub"
    and row.get("url") == "https://fstream.info/"
    and row.get("role") == "primary"
    for row in french.get("sources") or []
), french
assert any(
    row.get("type") == "search" and row.get("query") == '"French-stream" official domain'
    for row in french.get("sources") or []
), french

# Regression 2: a newly observed terminal becomes the registry current direct URL,
# while older terminals remain bounded fallback/address knowledge.
registry = {
    "providers": {
        "frenchstream": {
            "id": "frenchstream",
            "hub": "https://fstream.org/",
            "direct": "https://fs16.lol/",
            "direct_candidates": ["https://fs16.lol/", "https://fs09.lol/"],
            "allowed_terminal_hosts": ["fs16.lol", "fs09.lol"],
        }
    }
}
assert module.sync_registry_terminal(registry, "frenchstream", "https://fs27.lol") is True
row = registry["providers"]["frenchstream"]
assert row["hub"] == "https://fstream.org/"
assert row["direct"] == "https://fs27.lol/"
assert row["direct_candidates"][0] == "https://fs27.lol/"
assert "https://fs16.lol/" in row["direct_candidates"]
assert row["allowed_terminal_hosts"][0] == "fs27.lol"

pinned_registry = {
    "providers": {
        "kehflix": {
            "id": "kehflix",
            "direct": "https://kehflix.com/",
            "direct_authority": "operator_pin",
            "direct_candidates": ["https://kehflix.com/"],
            "allowed_terminal_hosts": ["kehflix.com"],
        }
    }
}
try:
    module.sync_registry_terminal(pinned_registry, "kehflix", "https://kehflix.lol")
except RuntimeError as exc:
    assert "operator_pin" in str(exc), exc
else:
    raise AssertionError("operator_pin terminal must refuse a contradictory hub observation")
assert pinned_registry["providers"]["kehflix"]["direct"] == "https://kehflix.com/"

# Regression 2a.1: a terminal observed by Domain must never resurrect a provider
# carrying an explicit manual-off lifecycle decision. The terminal remains
# bounded forensic address knowledge until a separate authority requalification
# clears manual_off_reason.
manual_off_registry = {
    "providers": {
        "showbox": {
            "id": "showbox",
            "manifest_status": "Désactivé",
            "direct": "https://www.showbox.media/",
            "direct_candidates": ["https://www.showbox.media/"],
            "allowed_terminal_hosts": ["showbox.media", "www.showbox.media"],
            "activation_eligible": False,
            "manual_off_reason": "manual_off_no_current_authority_search_only",
        }
    }
}
assert module.sync_registry_terminal(
    manual_off_registry,
    "showbox",
    "https://www.showbox.media",
) is True
manual_off_row = manual_off_registry["providers"]["showbox"]
assert manual_off_row["direct"] is None, manual_off_row
assert "https://www.showbox.media/" in manual_off_row["direct_candidates"], manual_off_row
assert manual_off_row["manual_off_reason"] == "manual_off_no_current_authority_search_only"

# Regression 2b: stale published domain CONFIG must be distinguishable from
# already-current structured authority.  This is the Kehflix state that used to
# make Domain Refresh report applied=0/bundles=0 forever.
stale_projection = {
    "officialSite": "https://kehflix.lol",
    "knownSite": "https://kehflix.lol/",
    "officialHub": "https://kehflix.wiki/",
    "domainSubstitutions": {"kehflix.wiki": "kehflix.lol"},
}
current_projection = {
    "officialSite": "https://kehflix.com/",
    "knownSite": "https://kehflix.com",
    "officialHub": "https://kehflix.wiki",
    "domainSubstitutions": {"kehflix.lol": "kehflix.com"},
}
assert module._normalized_domain_projection(stale_projection) != module._normalized_domain_projection(current_projection)
equivalent_current_projection = {
    "officialSite": "https://kehflix.com",
    "knownSite": "https://kehflix.com/",
    "officialHub": "https://kehflix.wiki/",
    "domainSubstitutions": {"KEHFLIX.LOL": "KEHFLIX.COM"},
}
assert module._normalized_domain_projection(current_projection) == module._normalized_domain_projection(equivalent_current_projection)

# Regression 2c: published domain projection drift is independent from this
# run's network-resolution verdict. A current provider whose accepted structured
# DATA is already authoritative must still be eligible for CONFIG-only repair.
assert "projection_scope_ids = sorted(selected or current_provider_ids)" in source
assert "provider_domain_projection_drift_ids(projection_scope_ids)" in source
assert "provider_domain_projection_drift_ids(resolved_provider_ids)" not in source

# Regression 2d: Domain Refresh may not publish unrelated current structured
# changes just because a provider's CONFIG bundle is being rotated for a domain.
published_data = {
    "providerId": "yflix",
    "officialSite": "https://old.example",
    "knownSite": "https://old.example",
    "officialHub": None,
    "domainSubstitutions": {"old.example": "old.example"},
    "apiRecipe": {"base": "https://enc-dec.app", "recipeKind": "typed-resolver-api"},
    "routes": ["/published-route"],
}
expected_data = {
    **published_data,
    "officialSite": "https://new.example",
    "knownSite": "https://new.example",
    "domainSubstitutions": {"old.example": "new.example"},
    "apiRecipe": None,
    "routes": ["/new-unrelated-route"],
}
domain_projected = module.project_domain_owned_config_data(published_data, expected_data)
assert domain_projected["officialSite"] == "https://new.example"
assert domain_projected["knownSite"] == "https://new.example"
assert domain_projected["domainSubstitutions"] == {"old.example": "new.example"}
assert domain_projected["apiRecipe"] == published_data["apiRecipe"]
assert domain_projected["routes"] == published_data["routes"]
assert domain_projected["providerId"] == "yflix"

# Regression 2e: CONFIG URL-list fields derived from domain authority may move
# only when the exact list delta is explained by the explicit host map.
published_runtime_urls = {
    "providerId": "demo",
    "officialSite": "https://new.example",
    "observedUrls": [
        "https://old.example/",
        "https://api.external.example/v1",
    ],
    "origins": [
        "https://old.example",
        "https://cdn.external.example",
    ],
}
expected_runtime_urls = {
    **published_runtime_urls,
    "observedUrls": [
        "https://new.example/",
        "https://api.external.example/v1",
    ],
    "origins": [
        "https://new.example",
        "https://cdn.external.example",
    ],
}
domain_patch = {
    "official_site": "https://new.example",
    "runtime_domain_replacements": {"old.example": "new.example"},
    "domain_substitutions": {"old.example": "new.example"},
}
runtime_projected = module.project_domain_owned_config_runtime_urls(
    published_runtime_urls,
    expected_runtime_urls,
    domain_patch,
)
assert runtime_projected["observedUrls"] == expected_runtime_urls["observedUrls"], runtime_projected
assert runtime_projected["origins"] == expected_runtime_urls["origins"], runtime_projected
assert runtime_projected["providerId"] == "demo"

# Recovery regression: the former broad projection could collapse intentional
# historical route knowledge into a duplicate current host (Anime-Sama shape).
overprojected = {
    "providerId": "demo",
    "observedUrls": ["https://new.example/", "https://new.example"],
    "origins": ["https://new.example", "https://new.example"],
}
expected_with_history = {
    "providerId": "demo",
    "observedUrls": ["https://old.example/", "https://new.example"],
    "origins": ["https://old.example", "https://new.example"],
}
recovered = module.project_domain_owned_config_runtime_urls(
    overprojected,
    expected_with_history,
    domain_patch,
)
assert recovered["observedUrls"] == expected_with_history["observedUrls"], recovered
assert recovered["origins"] == expected_with_history["origins"], recovered

# An unrelated structured-data mismatch is not Domain-owned and must be left
# untouched so the full audit can route it to the correct owner.
unrelated_expected = {
    **published_runtime_urls,
    "observedUrls": ["https://different.external.example/"],
    "origins": ["https://cdn.other.example"],
}
unrelated = module.project_domain_owned_config_runtime_urls(
    published_runtime_urls,
    unrelated_expected,
    domain_patch,
)
assert unrelated["observedUrls"] == published_runtime_urls["observedUrls"], unrelated
assert unrelated["origins"] == published_runtime_urls["origins"], unrelated


# Regression 2e.1: when only one historical origin is stale, do not reject the
# safe repair merely because other historical hosts are also substitution keys.
# PurStream exposed this exact shape: cat -> tech is stale, while ad/id remain
# deliberate historical/runtime evidence and must not collapse onto tech.
purstream_published = {
    "providerId": "purstream",
    "origins": [
        "https://purstream.cat",
        "https://api.purstream.ad",
        "https://purstream.ad",
        "https://purstream.id",
        "https://api.purstream.id",
        "https://api.purstream",
    ],
}
purstream_expected = {
    "providerId": "purstream",
    "origins": [
        "https://purstream.tech",
        "https://api.purstream.ad",
        "https://purstream.ad",
        "https://purstream.id",
        "https://api.purstream.id",
        "https://api.purstream",
    ],
}
purstream_patch = {
    "official_site": "https://purstream.tech",
    "runtime_domain_replacements": {
        "purstream.cat": "purstream.tech",
        "purstream.ad": "purstream.tech",
        "purstream.id": "purstream.tech",
    },
}
purstream_projected = module.project_domain_owned_config_runtime_urls(
    purstream_published,
    purstream_expected,
    purstream_patch,
)
assert purstream_projected["origins"] == purstream_expected["origins"], purstream_projected

# Regression 2f: multiple historical origins may have collapsed onto one
# current host under the former broad projection. Comparison may deduplicate
# only for recovery detection; the canonical history itself must be restored.
collapsed_history_published = {
    "providerId": "demo",
    "origins": ["https://new.example", "https://new.example", "https://external.example"],
}
collapsed_history_expected = {
    "providerId": "demo",
    "origins": [
        "https://new.example",
        "https://old-a.example",
        "https://external.example",
        "https://old-b.example",
    ],
}
collapsed_history_patch = {
    "official_site": "https://new.example",
    "runtime_domain_replacements": {
        "old-a.example": "new.example",
        "old-b.example": "new.example",
    },
    "domain_substitutions": {
        "old-a.example": "new.example",
        "old-b.example": "new.example",
    },
}
collapsed_history_recovered = module.project_domain_owned_config_runtime_urls(
    collapsed_history_published,
    collapsed_history_expected,
    collapsed_history_patch,
)
assert collapsed_history_recovered["origins"] == collapsed_history_expected["origins"], collapsed_history_recovered

# Regression 3: only domain-connected runtime maps follow a terminal rotation;
# unrelated API replacement DATA must remain untouched.
patch = {
    "official_site": "https://fs16.lol",
    "official_hub": "https://old-hub.invalid",
    "runtime_domain_replacements": {
        "fs09.lol": "fs16.lol",
        "api.example.old": "api.example.new",
        "fs27.lol": "fs16.lol",
    },
    "domain_substitutions": {"fs03.lol": "fs16.lol"},
    "replacements": {"legacy.fs.example": "fs16.lol"},
    "notes": ["must remain byte-for-byte unrelated"],
}
fields = module.sync_patch_domain_authority(
    patch,
    {"hub": "https://fstream.org/"},
    "https://fs27.lol",
)
assert "official_site" in fields and "official_hub" in fields
assert patch["official_site"] == "https://fs27.lol"
assert patch["official_hub"] == "https://fstream.org"
assert patch["runtime_domain_replacements"]["fs16.lol"] == "fs27.lol"
assert patch["runtime_domain_replacements"]["fs09.lol"] == "fs27.lol"
assert "fs27.lol" not in patch["runtime_domain_replacements"], "current host must not redirect backwards"
assert patch["runtime_domain_replacements"]["api.example.old"] == "api.example.new"
assert patch["notes"] == ["must remain byte-for-byte unrelated"]

# Publication liveness: preserve an already validated transaction only
# over non-executable evidence changes; all other source/authority drift must
# force a new Domain Refresh rather than graft stale provider bytes onto main.
assert "scripts/domain_refresh_publication_drift_gate.py" in text
assert 'git rebase --onto "$CURRENT_SHA" "$BASE_SHA" HEAD' in text
assert "FIELD_DOMAIN_PUBLICATION_REPLAYED evidence_only=true" in text
assert 'python scripts/reapply_published_overrides.py --check' in text
assert "FIELD_DOMAIN_PUBLICATION_SKIPPED reason=main_advanced" in text
assert 'publication=false' in text
assert 'gh workflow run domain-refresh.yml --repo "$GITHUB_REPOSITORY" --ref main -f mode=quick' not in text
assert "FIELD_DOMAIN_PUBLICATION_NOT_REQUEUED" in text
assert "reason=main_advanced targets=${TARGET_PROVIDERS:-all} policy=manual-low-priority" in text
assert "reason=push_race targets=${TARGET_PROVIDERS:-all} policy=manual-low-priority" in text
from domain_refresh_publication_drift_gate import classify_drift
safe, unsafe = classify_drift([
    "MEMORY.md",
    "PROVIDER_CENSUS_STATUS.md",
    "automation/provider-census-status.json",
    "automation/provider-authority-status.json",
    "automation/provider-disabled-recovery-queue.json",
    "automation/provider-census-proof-history.json",
    "automation/provider-repair-batch-plan-latest.json",
    "automation/provider-census-sharded-42301845438.json",
    "automation/provider-waf-browser-session-42301845438.json",
    "automation/provider-waf-browser-session-latest.json",
    "docs/repair-memory.md",
])
assert safe is True and unsafe == [], unsafe
for changed_source in (
    "scripts/brain_repair_runtime.py",
    "scripts/provider_patches/global_stream_identity_v1.py",
    "provider-hubs.json",
    "provider-overrides.json",
    "manifest.json",
    "providers/demo.js",
    "automation/provider-v3-static-knowledge.json",
    "automation/provider-disabled-lifecycle.json",
    ".github/workflows/domain-refresh.yml",
    "automation/provider-overrides.json",
    "automation/provider-v3-static-knowledge.json",
    "automation/provider-census-sharded-malicious.py",
    "automation/provider-waf-browser-session-42301845438.json.js",
    "automation/provider-waf-browser-session-abc.json",
    "automation/provider-census-sharded-42301845438.json/../../provider-overrides.json",
):
    safe, unsafe = classify_drift(["MEMORY.md", changed_source])
    assert safe is False and unsafe == [changed_source], (changed_source, unsafe)

print("CORE domain refresh v2 contract passed: hub registry authority + registry persistence + CONFIG-only rebuild + cache-safe bump + activation-neutral integrity")
