import importlib.util
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path('scripts').resolve()))
from provider_base_store import resolve_base
from provider_engine_normalizer import validate_provider_isolation


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Movix's historical multi-source bridge was retired. The current clean-v3
# provider-owned Lego is movix_runtime_v1.py; test the active adapter rather
# than keeping a dangling import to the removed bridge.
movix = load(Path('scripts/provider_patches/movix_runtime_v1.py'))
sanitizer = load(Path('scripts/provider_patches/stream_output_sanitizer.py'))

seed = 'module.exports={getStreams:function(){return Promise.resolve([])}};'
clean = movix.apply(seed)
assert 'NIAKVIO_MOVIX_RUNTIME_V1' in clean
assert '/api/swiftflow/movie/' in clean
assert '/api/wiflix/movie/' in clean
assert 'api.movix.fun' in clean
assert 'NIAKVIO_MOVIX_MULTI_SOURCE_V1' not in clean
assert movix.apply(clean) == clean

cfg = json.loads(Path('provider-overrides.json').read_text(encoding='utf-8'))
# Purstream may retain generic runtime/domain configuration, but no active
# Purstream-specific repair implementation is allowed in the provider chain.
purstream_cfg = cfg['provider_patches']['purstream']
assert not [
    path for path in purstream_cfg.get('patch_scripts', [])
    if '/purstream_' in str(path)
]
assert not [
    path for path in purstream_cfg.get('patch_script_options', {})
    if '/purstream_' in str(path)
]

# Toflix's historical official-endpoint Python patch was retired. ProviderBase
# owns common executable code; provider identity/domain DATA belongs to the
# materialized CONFIG block. Historical content-addressed ProviderBase files may
# coexist on disk, so authority must come from PROVENANCE rather than a glob.
# Toflix's historical official-endpoint patch and active provider row were
# retired. The active configuration and manifests must not reference them.
assert 'toflix' not in cfg['provider_patches']
assert 'toflix' not in (cfg.get('provider_capabilities') or {})
retired_toflix_patch = 'scripts/provider_patches/toflix_official_endpoint.py'
assert retired_toflix_patch not in Path('provider-overrides.json').read_text(encoding='utf-8')
assert not Path(retired_toflix_patch).exists()
manifest = json.loads(Path('manifest.json').read_text(encoding='utf-8'))
manifest_ids = {str(row.get('id') or '').strip().casefold() for row in manifest.get('scrapers', [])}
assert 'toflix' not in manifest_ids
vf_manifest = json.loads(Path('vf/manifest.json').read_text(encoding='utf-8'))
vf_manifest_ids = {str(row.get('id') or '').strip().casefold() for row in vf_manifest.get('scrapers', [])}
assert 'toflix' not in vf_manifest_ids

violations = validate_provider_isolation(cfg, Path('.').resolve())
assert violations == [], '\n'.join(violations)

with tempfile.TemporaryDirectory() as tmp:
    # macOS exposes /var as a symlink to /private/var. Resolve the synthetic
    # root just like validate_provider_isolation resolves each script path so
    # the containment check is platform-independent.
    root = Path(tmp).resolve()
    scripts = root / 'scripts' / 'provider_patches'
    scripts.mkdir(parents=True)
    (scripts / 'a.py').write_text('TARGET = "https://api.provider-b.example/v1/data"\n', encoding='utf-8')
    synthetic = {
        'provider_patches': {
            'provider-a': {'patch_scripts': ['scripts/provider_patches/a.py']},
            'provider-b': {'official_api': 'https://api.provider-b.example'},
        }
    }
    synthetic_violations = validate_provider_isolation(synthetic, root)
    assert len(synthetic_violations) == 1
    assert 'provider-a' in synthetic_violations[0] and 'provider-b' in synthetic_violations[0]

s = sanitizer.apply(
    'async function getStreams(){return []};module.exports={getStreams};',
    options={'blocked_hosts': ['fstream.top'], 'blocked_path_patterns': ['/troll/'], 'probe_direct_media': True, 'min_vod_duration_seconds': 60},
)
assert 'NUVIO_STREAM_OUTPUT_SANITIZER_V4' in s
assert 'fstream.top' in s
assert '/troll/' in s
assert 'minVodDurationSeconds' in s
assert 'total<config.minVodDurationSeconds' in s
assert sanitizer.apply(s, options={'blocked_hosts': ['fstream.top'], 'blocked_path_patterns': ['/troll/'], 'probe_direct_media': True, 'min_vod_duration_seconds': 60}) == s

hub_source = Path('scripts/resolve_provider_hubs.py').read_text()
assert 'provider-hubs.json' in hub_source
assert 'latest_telegram_domain' in hub_source
assert 'direct_fallback' in hub_source
assert 'persist_official_site_without_api' in hub_source
assert 'provider-domain-history.json' in hub_source
assert 'search_engine_urls' in hub_source
assert 'telegram_links' in hub_source
assert 'retained_last_known_good' in hub_source
print('provider-specific extraction adapters and isolation tests passed')
