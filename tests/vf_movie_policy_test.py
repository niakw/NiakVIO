#!/usr/bin/env python3
import json
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from current_provider_scope import projection_active_provider_ids
from activation_preservation_core_rehash import (
    configured_safety_quarantine as configured_safety_quarantine_rehash,
    validate as validate_activation_preservation_rehash,
)

overrides = json.loads((ROOT / 'provider-overrides.json').read_text())
hubs = json.loads((ROOT / 'provider-hubs.json').read_text())['providers']
manifest = json.loads((ROOT / 'manifest.json').read_text())['scrapers']
health_report = json.loads((ROOT / 'health-report.json').read_text())
type_policy = json.loads((ROOT / 'provider-type-policy.json').read_text())['providers']
catalog_doc = json.loads((ROOT / 'provider_catalog.json').read_text())
catalog_by_id = {str(row.get('canonicalId') or row.get('scraper', {}).get('id') or '').casefold(): row for row in catalog_doc.get('providers', []) if isinstance(row, dict)}
validator_spec = importlib.util.spec_from_file_location(
    'activation_validator_for_vf_policy',
    ROOT / 'scripts' / 'validate_activation_preservation.py',
)
assert validator_spec is not None and validator_spec.loader is not None
activation_validator = importlib.util.module_from_spec(validator_spec)
validator_spec.loader.exec_module(activation_validator)
patch_rows = activation_validator.provider_patch_rows(overrides)
provenance_rows = activation_validator.provenance_rows(
    json.loads((ROOT / 'PROVENANCE.json').read_text())
)
safety_rows = activation_validator.safety_finding_rows(
    json.loads((ROOT / 'automation' / 'nuvio-client-safety-findings.json').read_text())
)
by_id = {str(row['id']).lower(): row for row in manifest}
promotion_by_id = {
    str(row.get('id') or '').lower(): row
    for row in health_report.get('providers', [])
    if isinstance(row, dict) and str(row.get('id') or '').strip()
}
patches = overrides['provider_patches']
official = overrides['official_domain_hubs']

# The repository-wide activation contract is authoritative for every historical
# LKG provider. This deliberately replaces provider-specific "must be enabled"
# assertions: an inconclusive CI result cannot shrink the LKG, while a genuinely
# conclusive disable/quarantine is allowed by the same global validator.
activation_errors = validate_activation_preservation_rehash()
assert not activation_errors, activation_errors
rehash_source = (ROOT / 'scripts' / 'activation_preservation_core_rehash.py').read_text(encoding='utf-8')
assert "FIELD_ACTIVATION_LKG_RESTORE_RETIRED" in rehash_source
assert "restore_inconclusive_previous_state()\n" not in rehash_source.split("def validate() -> list[str]:", 1)[1].split("def ", 1)[0]

# Mainstream VF movie providers must remain represented as movie-capable
# providers. Activation follows the current deep proof policy: a provider may
# stay enabled, or this exact deep run must record a conclusive failed-gate
# decision, or a complete client-lab/configured quarantine or publication-scoped
# catalogue-audit quarantine must match the currently inert bundle.
# CI-inconclusive/network-only evidence may never silently shrink the catalogue.
# This mirrors release-integrity activation preservation, including deterministic
# Core rehashes of an already-inert quarantine bundle, rather than hard-coding
# stale pre-audit promotion state.
historical_vf_movie_witnesses = {
    'purstream', 'frenchstream', 'streamzo', 'movix', 'coflix', 'wookafr',
    'flemmix', 'nakios', 'toflix', 'papadustream',
}
# Historical campaign names are witnesses only. Current catalogue scope is the
# authority; archived/removed identities must not be resurrected by a test.
expected_vf_movie = historical_vf_movie_witnesses & set(by_id)
conclusive_disable_actions = {
    'published-disabled-failed-gates',
    'published-disabled-probation-or-performance',
    'disabled-sustained-outage',
}
learning_deferred_actions = {
    'preserved-published-state-clean-candidate-pending',
}
for provider_id in sorted(expected_vf_movie):
    row = by_id[provider_id]
    assert 'movie' in row['supportedTypes'], provider_id
    if row['enabled'] is True:
        assert provider_id in projection_active_provider_ids(), provider_id
        continue
    safety_accepted, _ = configured_safety_quarantine_rehash(
        provider_id,
        row,
        patch_rows.get(provider_id),
        provenance_rows.get(provider_id),
        safety_rows.get(provider_id),
    )
    if safety_accepted:
        continue
    audit_accepted, _ = activation_validator.catalogue_audit_safety_quarantine(
        row,
        provenance_rows.get(provider_id),
    )
    if audit_accepted:
        continue
    report = promotion_by_id[provider_id]
    action = str(report.get('action') or '')
    assert report.get('enabled') is False, provider_id
    assert action != 'published-disabled-ci-inconclusive-no-valid-runtime-evidence', provider_id
    if action in learning_deferred_actions:
        provenance = provenance_rows.get(provider_id) or {}
        assert provenance.get('clean_reconstruction_candidate') is True, provider_id
        assert provenance.get('clean_reconstruction_verified') is not True, provider_id
        # The exact candidate role label is diagnostic metadata and may change
        # while Learning/Deep owns the pending state. The publication action plus
        # candidate=true and verified!=true are the durable contract.
        # Publication/Core rehash may legitimately change the derived bundle
        # filename while the durable candidate state is unchanged. Pending
        # Learning state is identified by provenance/action, never by bundle SHA.
        assert row.get('enabled') is False, provider_id
        assert not report.get('failed_gates'), provider_id
        continue
    assert action in conclusive_disable_actions, (provider_id, action)
    if action != 'disabled-sustained-outage':
        assert report.get('failed_gates'), provider_id

# User-confirmed type policy is a sparse semantic constraint for current
# provider_catalog identities. It never owns catalogue membership, activation,
# or manifest transport aliases.
assert int(json.loads((ROOT / 'provider-type-policy.json').read_text()).get('schema_version') or 0) >= 2
archived_bases = {
    path.name.split('--base--')[0].casefold()
    for path in (ROOT / 'provider-old' / 'provider-bases').glob('*--base--*.js')
}
current_type_policy = {key: value for key, value in type_policy.items() if key in catalog_by_id}
archived_only_policy = set(type_policy) - set(catalog_by_id)
assert archived_only_policy <= archived_bases, sorted(archived_only_policy - archived_bases)
for provider_id, rule in sorted(current_type_policy.items()):
    record = catalog_by_id[provider_id]
    scraper = record['scraper']
    desired = [str(value).strip().casefold() for value in rule.get('supportedTypes', [])]
    assert desired, provider_id
    assert 'canonicalSupportedTypes' not in scraper, provider_id
    actual_catalog = [str(value).strip().casefold() for value in scraper.get('supportedTypes', [])]
    assert actual_catalog == desired, (provider_id, actual_catalog, desired)
    manifest_row = by_id.get(provider_id)
    if manifest_row is not None:
        semantic = manifest_row.get('canonicalSupportedTypes')
        if not isinstance(semantic, list) or not semantic:
            semantic = manifest_row.get('supportedTypes') or []
        semantic = [str(value).strip().casefold() for value in semantic]
        assert semantic == desired, (provider_id, semantic, desired)

# Representative current curated mappings.
assert type_policy['papadustream']['supportedTypes'] == ['movie', 'tv', 'anime']
assert patches['papadustream']['published_types'] == ['movie', 'tv', 'anime']
assert type_policy['purstream']['supportedTypes'] == ['movie', 'tv']
assert patches['purstream']['published_types'] == ['movie', 'tv']

policy_check = subprocess.run(
    [sys.executable, str(ROOT / 'scripts' / 'restore_provider_type_policy.py')],
    cwd=ROOT,
    text=True,
    capture_output=True,
    check=False,
)
assert policy_check.returncode == 0, policy_check.stdout + policy_check.stderr
assert 'mode=check' in policy_check.stdout

# Removed historical identities are never resurrected by a policy test.
assert 'goated' not in catalog_by_id
assert 'goated' not in by_id

# Playback capability is a catalogue-wide contract, not a provider-specific
# exception list. When a provider explicitly says the external player is not
# required, it must advertise at least one direct-media format that the shared
# direct-media probe understands. MPEG-DASH is first-class direct media here:
# direct_media_probe.cjs validates MPD structure alongside HLS and binary media.
direct_media_formats = {'mp4', 'mkv', 'm3u8', 'dash'}
for provider_id, row in sorted(by_id.items()):
    flag = row.get('supportsExternalPlayer')
    if flag is None:
        continue
    assert isinstance(flag, bool), (provider_id, flag)
    if flag is False:
        formats = {str(value).strip().lower() for value in row.get('formats', [])}
        assert formats & direct_media_formats, (provider_id, sorted(formats))

vf_by_id = {
    str(row['id']).lower(): row
    for row in json.loads((ROOT / 'vf' / 'manifest.json').read_text())['scrapers']
}
assert 'movie' in catalog_by_id['frenchstream']['scraper']['supportedTypes']
assert 'movie' in vf_by_id['frenchstream']['supportedTypes']
assert 'frenchstream' not in by_id  # VF-only projection
assert not ({'dahmermovies', 'dahmermovies-tv'} & set(by_id))
assert not list((ROOT / 'providers').glob('dahmermovies*.js'))

# A hub/Telegram page is a discovery source, never a terminal provider route.
assert hubs['flemmix']['hub'].rstrip('/') != hubs['flemmix']['direct'].rstrip('/')
assert hubs['coflix']['hub'].rstrip('/') != hubs['coflix']['direct'].rstrip('/')
assert hubs['flemmix']['direct'].startswith('https://flemmix.')
assert hubs['coflix']['direct'].startswith('https://coflix.')
for provider_id in ('streamzo', 'frenchstream'):
    assert hubs[provider_id].get('hub') is None, provider_id
assert hubs['streamzo']['direct'].startswith('https://streamzo.')
assert 'fs11.site' in hubs['frenchstream']['direct']
for provider_id in ('coflix', 'streamzo', 'flemmix'):
    assert hubs[provider_id].get('terminal_markers'), provider_id

# API-backed providers may not persist a new site address unless a meaningful
# API route is also validated. This controls domain mutation, not activation.
for provider_id in ('purstream', 'movix', 'nakios'):
    cfg = official[provider_id]
    assert cfg.get('require_api_validation') is True, provider_id
    assert cfg.get('persist_official_site_without_api') is False, provider_id
    assert 404 not in cfg.get('api_success_statuses', []), provider_id
    if provider_id == 'movix':
        assert cfg.get('api_route_discovery') is True, provider_id
        assert not cfg.get('api_probe_routes'), provider_id
        assert 'fstream' in cfg.get('obsolete_route_tokens', []), provider_id
    else:
        assert cfg.get('api_probe_routes'), provider_id

# Current VF providers use ProviderBase DATA + Provider Lego + Core options.
# The retired vf_catalogue_recovery patch chain must not return. Catalogue and
# stream safety are Core-owned; providers only declare declarative options.
for retired in (
    'scripts/provider_patches/vf_catalogue_recovery.py',
    'scripts/provider_patches/nuvio_tv_target_media_v4.py',
    'scripts/provider_patches/hls_master_audio_preserver_v1.py',
):
    assert not (ROOT / retired).exists(), retired
for provider_id, adapter in (
    ('frenchstream', 'scripts/provider_patches/frenchstream_runtime_v4.py'),
    ('movix-fr', 'scripts/provider_patches/movix_fr_runtime_v1.py'),
    ('coflix', 'scripts/provider_patches/coflix_runtime_v1.py'),
    ('flemmix', 'scripts/provider_patches/flemmix_runtime_v1.py'),
    ('streamzo', 'scripts/provider_patches/streamzo_runtime_v1.py'),
):
    patch = patches[provider_id]
    assert adapter in patch.get('provider_lego_scripts', []), provider_id
    assert not patch.get('patch_scripts'), provider_id
    assert (ROOT / adapter).is_file(), adapter
for provider_id in ('coflix', 'flemmix', 'streamzo'):
    patch = patches[provider_id]
    sanitizer = patch['core_options']['stream_sanitizer']
    assert 'fstream.top' in sanitizer.get('blocked_hosts', []), provider_id
    # A path name is not proof of invalid media. The response body must prove
    # `#EXTM3U`; HTML/403 responses and the known fake host remain rejected.
    assert '/troll/' not in sanitizer.get('blocked_path_patterns', []), provider_id
assert not patches['frenchstream'].get('core_options')

streamzo_shared = patches['streamzo']['core_options']['catalogue_alias_recovery']
assert streamzo_shared.get('authoritative') is True, 'streamzo'
assert isinstance(streamzo_shared.get('search_paths'), list), 'streamzo'
assert '/{slug}' in streamzo_shared.get('direct_paths', []), 'streamzo'
assert '/series/{slug}' in streamzo_shared.get('direct_paths', []), 'streamzo'
assert streamzo_shared.get('mirror_routes') == [], 'streamzo'
assert patches['coflix']['core_options']['stream_sanitizer'].get('max_probes') == 40

# Prefix collisions such as flemmix.me -> flemmix.men may never create .menn.
for path in (ROOT / 'providers').glob('*.js'):
    text = path.read_text(encoding='utf-8', errors='ignore')
    assert not re.search(r'flemmix\.men+n', text, re.I), path.name

promoter = (ROOT / 'scripts/promote_candidates.py').read_text()
assert 'policy_types or list(dict.fromkeys(curated_types + explicit_types))' in promoter
print('VF movie publication policy tests passed')
