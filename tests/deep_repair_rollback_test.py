#!/usr/bin/env python3
from __future__ import annotations
import hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARKER = '[Nuvio Runtime Repair] Using fixture title metadata'
# These published artifacts must never contain the rejected metadata-context
# marker. Manifest, provenance and hashes must describe the exact current bytes;
# fixed historical SHAs would incorrectly reject legitimate artifact rotation.
ROLLBACK_PROVIDERS = {'anime-ultime', 'dulourd', 'waveanime'}
ALLOWED_SOURCES = {'gowaru', 'published-baseline', 'nuvio'}
OLD = {
    'providers/anime-ultime--nuvio--f4764da821cbba42.js',
    'providers/dulourd--published-baseline--5801a7212df4ccfd.js',
    'providers/waveanime--nuvio--ddb3016b783859b3.js',
    'providers/wookafr--published-baseline--0e26ebd372c411f5.js',
}

manifest = json.loads((ROOT / 'manifest.json').read_text())
entries = {str(row.get('id')).casefold(): row for row in manifest.get('scrapers', [])}
provenance = json.loads((ROOT / 'PROVENANCE.json').read_text()).get('providers', {})
for provider_id in sorted(ROLLBACK_PROVIDERS):
    if provider_id not in entries:
        assert not any(
            item.get('profile') == 'metadata_context_recovery'
            for item in provenance.get(provider_id, {}).get('local_patches', [])
            if isinstance(item, dict)
        )
        continue
    relative = entries[provider_id]['filename']
    target = ROOT / relative
    assert target.is_file(), relative
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    assert MARKER not in target.read_text(encoding='utf-8', errors='strict')

    name = target.name
    prefix = f'{provider_id}--'
    suffix = f'--{digest[:16]}.js'
    assert name.startswith(prefix) and name.endswith(suffix), name
    source = name[len(prefix):-len(suffix)]
    assert source in ALLOWED_SOURCES, (provider_id, source)

    row = provenance[provider_id]
    assert row['published_filename'] == relative
    assert row['sha256'] == digest
    assert not any(item.get('profile') == 'metadata_context_recovery' for item in row.get('local_patches', []) if isinstance(item, dict))

# WookaFR was manually validated in Nuvio and may move through a newer accepted
# content-addressed lineage (upstream Nuvio, adaptive repair, immutable Desktop
# runtime compatibility, or a repository-wide playback patch). The invariant is
# the published bytes/hash and provenance, not one historical lineage label.
if 'wookafr' in entries:
    wookafr_relative = entries['wookafr']['filename']
    wookafr_target = ROOT / wookafr_relative
    assert wookafr_target.is_file(), wookafr_relative
    wookafr_digest = hashlib.sha256(wookafr_target.read_bytes()).hexdigest()
    wookafr_name = wookafr_target.name
    wookafr_prefix = 'wookafr--'
    wookafr_suffix = f'--{wookafr_digest[:16]}.js'
    assert wookafr_name.startswith(wookafr_prefix) and wookafr_name.endswith(wookafr_suffix), wookafr_name
    wookafr_source = wookafr_name[len(wookafr_prefix):-len(wookafr_suffix)]
    assert wookafr_source in {'nuvio', 'adaptive-repair', 'desktop-runtime-v1'}, wookafr_source
    assert MARKER not in wookafr_target.read_text(encoding='utf-8', errors='strict')
    assert entries['wookafr']['enabled'] is True
    assert provenance['wookafr']['published_filename'] == wookafr_relative
    assert provenance['wookafr']['sha256'] == wookafr_digest

for relative in OLD:
    assert not (ROOT / relative).exists(), relative
print('deep repair rollback test passed')
