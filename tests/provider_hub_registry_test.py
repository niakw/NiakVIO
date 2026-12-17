import copy
import importlib.util
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

spec = importlib.util.spec_from_file_location('resolver', ROOT / 'scripts' / 'resolve_provider_hubs.py')
resolver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(resolver)

config = json.loads((ROOT / 'provider-overrides.json').read_text())
hubs = resolver.merge_hub_registry(config)
for provider_id in ('frenchstream', 'movix', 'nakios', 'toflix', 'flemmix', 'wookafr', '4khdhub', 'movies4u'):
    assert provider_id in hubs, provider_id
    assert hubs[provider_id].get('direct_fallback'), provider_id
    assert hubs[provider_id].get('sources') or hubs[provider_id].get('direct_candidates'), provider_id

# Frenchstream has a stable address hub but an intentionally rotating terminal.
# The regression must follow current registry authority instead of pinning an
# ephemeral fsXX.lol generation. fstream.top is an output/player host only.
raw_registry = json.loads((ROOT / 'provider-hubs.json').read_text())
french_registry = raw_registry['providers']['frenchstream']
current_french_host = resolver.host(french_registry['direct'])
assert any(
    row.get('type') == 'hub'
    and row.get('url') == 'https://fstream.info/'
    and row.get('role') == 'primary'
    for row in french_registry.get('sources') or []
), french_registry
french_hosts = {resolver.host(url) for url in hubs['frenchstream']['direct_candidates']}
assert current_french_host in french_hosts, (current_french_host, french_hosts)
assert resolver.host(hubs['frenchstream']['direct_fallback']) == current_french_host
assert 'fstream.top' in hubs['frenchstream']['blocked_hosts']
assert resolver.same_brand('frenchstream', 'https://fs17.lol/', hubs['frenchstream'])

# Domain rollbacks/rotations must not create replacement cycles.
cycle_config = {
    'provider_patches': {
        'frenchstream': {
            'official_site': 'https://fs16.lol/',
            'replacements': {'fs03.lol': 'fs16.lol'},
            'runtime_domain_replacements': {'fs03.lol': 'fs16.lol'},
            'required_values': ['fs16.lol'],
        }
    }
}
cycle_hub = copy.deepcopy(hubs['frenchstream'])
resolver.update_provider_patch(cycle_config, 'frenchstream', cycle_hub, 'https://fs03.lol/', None, {})
cycle_patch = cycle_config['provider_patches']['frenchstream']
assert 'fs03.lol' not in cycle_patch['replacements']
assert cycle_patch['replacements']['fs16.lol'] == 'fs03.lol'
assert cycle_patch['required_values'] == []

# Provider Lego top-level site roots follow the same authoritative terminal
# rotation. Mirror arrays are deliberately left intact because they can encode
# distinct valid authorities.
lego_config = {
    'provider_patches': {
        'animevostfr': {
            'official_site': 'https://v2.animevostfr.example/',
            'replacements': {},
            'runtime_domain_replacements': {},
            'provider_lego_options': {
                'scripts/provider_patches/animevostfr_runtime_v1.py': {
                    'base': 'https://v2.animevostfr.example',
                    'maxStreams': 6,
                    'bases': [
                        {'base': 'https://v2.animevostfr.example'},
                        {'base': 'https://mirror.example'},
                    ],
                }
            },
        }
    }
}
lego_hub = {
    'hub': None,
    'sources': [{'type': 'redirect', 'url': 'https://v2.animevostfr.example/', 'priority': 100}],
    'direct_candidates': ['https://animevostfr.example/', 'https://v2.animevostfr.example/'],
    'historical_terminal_candidates': ['https://v2.animevostfr.example/'],
    'allowed_terminal_hosts': ['animevostfr.example', 'v2.animevostfr.example'],
}
resolver.update_provider_patch(
    lego_config,
    'animevostfr',
    lego_hub,
    'https://animevostfr.example/',
    None,
    {},
)
lego_patch = lego_config['provider_patches']['animevostfr']
lego_options = lego_patch['provider_lego_options']['scripts/provider_patches/animevostfr_runtime_v1.py']
assert lego_options['base'] == 'https://animevostfr.example', lego_options
assert lego_options['bases'][0]['base'] == 'https://v2.animevostfr.example', lego_options
assert lego_options['bases'][1]['base'] == 'https://mirror.example', lego_options


# Flat executable base pools and proof bases are safe to reconcile when an
# explicit old->current mapping exists. Unmapped mirror hosts remain intact.
flat_config = {
    'provider_patches': {
        'demo': {
            'official_site': 'https://demo-new.example',
            'replacements': {'demo-old.example': 'demo-new.example'},
            'runtime_domain_replacements': {'demo-old.example': 'demo-new.example'},
            'proof_search_bases': [
                'https://demo-old.example/search',
                'https://demo-new.example/search',
                'https://mirror.example/search',
            ],
            'proof_detail_bases': [
                'https://demo-old.example/detail',
                'https://mirror.example/detail',
            ],
            'provider_lego_options': {
                'scripts/provider_patches/demo.py': {
                    'bases': ['https://demo-old.example', 'https://mirror.example'],
                    'maxStreams': 6,
                }
            },
        }
    }
}
flat_hub = {
    'hub': None,
    'sources': [],
    'direct_candidates': ['https://demo-new.example/', 'https://demo-old.example/'],
    'historical_terminal_candidates': ['https://demo-old.example/'],
    'allowed_terminal_hosts': ['demo-new.example', 'demo-old.example'],
}
resolver.update_provider_patch(
    flat_config, 'demo', flat_hub, 'https://demo-new.example/', None, {}
)
flat = flat_config['provider_patches']['demo']
assert flat['proof_search_bases'] == [
    'https://demo-new.example/search',
    'https://mirror.example/search',
], flat
assert flat['proof_detail_bases'] == [
    'https://demo-new.example/detail',
    'https://mirror.example/detail',
], flat
assert flat['provider_lego_options']['scripts/provider_patches/demo.py']['bases'] == [
    'https://demo-new.example',
    'https://mirror.example',
], flat
assert flat['provider_lego_options']['scripts/provider_patches/demo.py']['maxStreams'] == 6

# Provider-specific endpoint bootstraps follow the same resolved domain.
toflix_config = {
    'provider_patches': {
        'toflix': {
            'official_site': 'https://tfx05.lol/',
            'replacements': {'toflix.site': 'tfx05.lol'},
            'runtime_domain_replacements': {'toflix.site': 'tfx05.lol'},
            'required_values': ['tfx05.lol'],
            'patch_scripts': ['scripts/provider_patches/toflix_official_endpoint.py'],
            'patch_script_options': {},
        }
    }
}
resolver.update_provider_patch(toflix_config, 'toflix', hubs['toflix'], 'https://tfx06.lol/', 'https://api.tfx06.lol', {})
toflix_patch = toflix_config['provider_patches']['toflix']
toflix_options = toflix_patch['patch_script_options']['scripts/provider_patches/toflix_official_endpoint.py']
assert toflix_options['site'] == 'https://tfx06.lol'
assert toflix_options['fallback_api'] == 'https://api.tfx06.lol/toflix_api.php'

movix_config = {
    'provider_patches': {
        'movix': {
            'official_site': 'https://movix.fun/',
            'replacements': {'movix.cash': 'movix.fun'},
            'runtime_domain_replacements': {'movix.cash': 'movix.fun'},
            'required_values': ['movix.fun'],
            'fixed_endpoint': {'resolver_function': 'detectApi', 'api': 'https://api.movix.fun', 'referer': 'https://movix.fun/'},
            'api_recipe': {'base': 'https://api.movix.fun', 'referer': 'https://movix.fun/', 'movieRoute': '/api/catalog/movie/{id}'},
            'patch_scripts': ['scripts/provider_patches/vf_catalogue_recovery.py'],
            'patch_script_options': {
                'scripts/provider_patches/vf_catalogue_recovery.py': {
                    'strategy': 'api_fixed',
                    'base_url': 'https://movix.fun',
                    'api_url': 'https://api.movix.fun',
                }
            },
        }
    }
}
resolver.update_provider_patch(movix_config, 'movix', hubs['movix'], 'https://movix.example/', 'https://api.movix.example', {})
movix_patch = movix_config['provider_patches']['movix']
assert movix_patch['fixed_endpoint']['api'] == 'https://api.movix.example'
assert movix_patch['fixed_endpoint']['referer'] == 'https://movix.example/'
assert movix_patch['api_recipe']['base'] == 'https://api.movix.example'
assert movix_patch['api_recipe']['referer'] == 'https://movix.example/'
movix_recovery = movix_patch['patch_script_options']['scripts/provider_patches/vf_catalogue_recovery.py']
assert movix_recovery['base_url'] == 'https://movix.example'
assert movix_recovery['api_url'] == 'https://api.movix.example'
assert hubs['movix']['hub'] == 'https://movix.online/'
assert resolver.host(hubs['movix']['direct_fallback']) == 'movix.fun'
assert 'fstream.top' in hubs['movix']['blocked_hosts']

movix_html = '<a href="https://movix.fun/">Accéder à Movix</a>'
movix_candidates, preferred = resolver.choose_official('movix', hubs['movix'], hubs['movix']['hub'], movix_html)
assert preferred == 'https://movix.fun'
assert movix_candidates and isinstance(movix_candidates[0], dict), movix_candidates
assert movix_candidates[0].get('score') is not None, movix_candidates
assert movix_candidates[0]['score'] >= 80

# Purstream's wiki can render its current address dynamically. The official
# Telegram announcements are a second authoritative route source, so a hub HTML
# placeholder cannot strand the resolver on an old terminal.
purstream_sources = hubs['purstream'].get('sources') or []
assert any(
    source.get('type') == 'telegram_public'
    and str(source.get('url') or '').rstrip('/') == 'https://t.me/s/purstreamm'
    for source in purstream_sources
)

# Root-only API discovery must not erase a proven provider base path.
purstream_route_config = {
    'provider_patches': {
        'purstream': {
            'official_site': 'https://purstream.id',
            'official_api': 'https://api.purstream.id/api/v1',
            'replacements': {},
            'runtime_domain_replacements': {},
            'fixed_endpoint': {
                'resolver_function': 'detectPurstreamDomain',
                'api': 'https://api.purstream.id/api/v1',
                'referer': 'https://purstream.id/',
            },
            'api_recipe': {
                'base': 'https://api.purstream.id/api/v1',
                'referer': 'https://purstream.id/',
                'movieRoute': '/media/{id}/sheet',
            },
        }
    }
}
resolver.update_provider_patch(
    purstream_route_config,
    'purstream',
    hubs['purstream'],
    'https://purstream.id',
    'https://api.purstream.id',
    {},
)
purstream_route_patch = purstream_route_config['provider_patches']['purstream']
assert purstream_route_patch['official_api'] == 'https://api.purstream.id/api/v1'
assert purstream_route_patch['fixed_endpoint']['api'] == 'https://api.purstream.id/api/v1'
assert purstream_route_patch['api_recipe']['base'] == 'https://api.purstream.id/api/v1'

# Telegram selection must use the highest message id rather than document
# position. This remains correct with pinned or reordered messages.
wooka_html = '''
<div class="tgme_widget_message" data-post="Wookafr2/120">
  <div>Wooka : nouvelle adresse officielle</div>
  <a href="https://wookafr.old/">Accéder au site</a>
</div>
<div class="tgme_widget_message" data-post="Wookafr2/131">
  <div>Wooka : URL du nouveau site officiel</div>
  <a href="https://wookafr.center/">Ouvrir Wooka</a>
</div>
<div class="tgme_widget_message" data-post="Wookafr2/125">
  <div>Partenaire externe</div>
  <a href="https://unrelated.example/">Voir le partenaire</a>
</div>
'''
wooka_candidates, preferred = resolver.choose_official('wookafr', hubs['wookafr'], hubs['wookafr']['hub'], wooka_html)
assert preferred == 'https://wookafr.center'
assert wooka_candidates and isinstance(wooka_candidates[0], dict), wooka_candidates
assert wooka_candidates[0].get('message_id') is not None, wooka_candidates
assert wooka_candidates[0]['message_id'] == 131
assert all(resolver.host(row['url']) != 'unrelated.example' for row in wooka_candidates)


# Six curated address contracts from hub_6.xlsx must remain explicit and
# independently testable. Hubs are discovery sources; only terminal sites can
# become provider routes.
for provider_id in ('1shows', 'allwish', 'anidb', 'cinefreak', 'moonflix', 'zinkmovies'):
    assert provider_id in hubs, provider_id
    assert hubs[provider_id].get('sources'), provider_id
    assert hubs[provider_id].get('direct_candidates'), provider_id

assert hubs['1shows']['hub'] == 'https://flixnetwork.is/'
assert not resolver.is_http_url('https://${esc(s.domain)}/')
one_shows_html = '''
<article class="tile" data-domain="1flixto.icu" data-search="1flixto.icu 1flix.to">
  <span class="tile-domain">1flixto.icu</span>
  <p class="tile-alt">Alternative to <b>1flix.to</b></p>
  <a class="t-visit" href="https://1flixto.icu">Visit →</a>
</article>
'''
one_shows_candidates, preferred = resolver.choose_official(
    '1shows', hubs['1shows'], hubs['1shows']['hub'], one_shows_html
)
assert preferred == 'https://1flixto.icu'
assert resolver.same_brand('1shows', preferred, hubs['1shows'])

assert hubs['allwish']['resolver'] == 'telegram_description'
allwish_html = '''
<div class="tgme_channel_info">
  <div class="tgme_channel_info_description">All-Wish official domain:
    <a href="https://all-wish.me/">https://all-wish.me/</a>
  </div>
</div>
<div class="tgme_widget_message" data-post="allwishme/44">
  <div>Latest community post</div>
  <a href="https://example.org/">example.org</a>
</div>
'''
_allwish_candidates, preferred = resolver.choose_official(
    'allwish', hubs['allwish'], hubs['allwish']['hub'], allwish_html
)
assert preferred == 'https://all-wish.me'

assert not hubs['anidb'].get('hub')
assert resolver.host(hubs['anidb']['direct_fallback']) == 'anidb.pics'
assert {resolver.host(url) for url in hubs['anidb']['direct_candidates']} == {'anidb.pics'}
assert hubs['anidb']['search_role'] == 'supplementary'

assert hubs['cinefreak']['resolver'] == 'latest_telegram_domain'
cinefreak_html = '''
<div class="tgme_widget_message" data-post="cinefreaktop/90">
  <div>CineFreak : nouvelle adresse officielle</div>
  <a href="https://example.invalid/">example.invalid</a>
  <a href="https://cinefreak.ch/">cinefreak.ch</a>
  <a href="https://example.org/">example.org</a>
</div>
'''
cinefreak_candidates, preferred = resolver.choose_official(
    'cinefreak', hubs['cinefreak'], hubs['cinefreak']['hub'], cinefreak_html
)
assert preferred == 'https://cinefreak.ch'
assert cinefreak_candidates and isinstance(cinefreak_candidates[0], dict), cinefreak_candidates
assert cinefreak_candidates[0].get('url') is not None, cinefreak_candidates
assert resolver.host(cinefreak_candidates[0]['url']) == 'cinefreak.ch'

assert hubs['moonflix']['resolver'] == 'latest_telegram_domain'
moonflix_html = '''
<div class="tgme_widget_message" data-post="Moonflix_official_Channel/120">
  <div>MoonFlix : URL du nouveau site officiel</div>
  <a href="https://moonflix.website/browse">MoonFlix</a>
</div>
'''
_moonflix_candidates, preferred = resolver.choose_official(
    'moonflix', hubs['moonflix'], hubs['moonflix']['hub'], moonflix_html
)
assert preferred == 'https://moonflix.website/browse'

assert hubs['zinkmovies']['hub'] == 'https://zinkmovies.org/'
zink_html = '<a href="https://new3.zinkmovies.mobi/" rel="nofollow noindex">Click Here to Enter</a>'
_zink_candidates, preferred = resolver.choose_official(
    'zinkmovies', hubs['zinkmovies'], hubs['zinkmovies']['hub'], zink_html
)
assert preferred == 'https://new3.zinkmovies.mobi'

# Route authority order: hub > explicit direct > search/LKG. Historical
# routes are never allowed to override a declared source.
authority_history = {
    'current': {'url': 'https://stale.example/', 'host': 'stale.example'}
}
hub_authority_cfg = {
    'hub': 'https://hub.example/',
    'sources': [{'type': 'hub', 'url': 'https://hub.example/', 'priority': 110}],
    'direct_candidates': ['https://direct.example/'],
    'direct_fallback': 'https://direct.example/',
}
assert resolver.has_authoritative_hub_source(hub_authority_cfg)
assert resolver._seed_known_candidates(hub_authority_cfg, authority_history) == []

direct_authority_cfg = {
    'hub': None,
    'sources': [],
    'direct_candidates': ['https://direct.example/'],
    'direct_fallback': 'https://direct.example/',
}
assert resolver.has_authoritative_direct_source(direct_authority_cfg)
direct_seed = resolver._seed_known_candidates(direct_authority_cfg, authority_history)
assert [row['source_type'] for row in direct_seed] == ['curated_direct']
assert all(row['source_type'] != 'history_lkg' for row in direct_seed)

# A community/reference hub is useful fallback discovery but is not publication
# authority and must never suppress an explicit current direct candidate.
supplementary_authority_cfg = {
    'hub': None,
    'sources': [{
        'type': 'hub',
        'url': 'https://index.example/',
        'priority': 130,
        'role': 'supplementary',
    }],
    'direct_candidates': ['https://direct.example/'],
    'direct_fallback': 'https://direct.example/',
}
assert resolver.source_role_is_supplementary(supplementary_authority_cfg['sources'][0])
assert resolver.source_role_is_fallback(supplementary_authority_cfg['sources'][0])
assert not resolver.has_authoritative_hub_source(supplementary_authority_cfg)
assert resolver.has_authoritative_direct_source(supplementary_authority_cfg)
supplementary_seed = resolver._seed_known_candidates(supplementary_authority_cfg, authority_history)
assert [row['url'] for row in supplementary_seed] == ['https://direct.example']
assert all(row['source_type'] == 'curated_direct' for row in supplementary_seed)

fallback_authority_cfg = {
    'hub': None,
    'sources': [],
    'direct_candidates': [],
    'direct_fallback': 'https://direct.example/',
}
assert resolver.has_authoritative_direct_source(fallback_authority_cfg)
fallback_seed = resolver._seed_known_candidates(fallback_authority_cfg, authority_history)
assert [row['url'] for row in fallback_seed] == ['https://direct.example']
assert all(row['source_type'] != 'history_lkg' for row in fallback_seed)

lkg_only_cfg = {'hub': None, 'sources': [], 'direct_candidates': []}
lkg_seed = resolver._seed_known_candidates(lkg_only_cfg, authority_history)
assert [row['source_type'] for row in lkg_seed] == ['history_lkg']

# A temporary authoritative-hub outage preserves the last published terminal as
# LKG without pretending it was freshly validated. This is the Purstream failure
# mode observed on Nuvio: dynamic/empty hub HTML must not become an empty route.
purstream_retained_cfg = copy.deepcopy(hubs['purstream'])
purstream_retained_cfg['_published_official_site'] = 'https://purstream.id'
assert resolver.retained_lkg_site('purstream', purstream_retained_cfg, {}) == 'https://purstream.id'
purstream_history = {
    'current': {
        'url': 'https://purstream.id',
        'host': 'purstream.id',
        'source_type': 'hub',
        'source': 'https://purstream.wiki/',
    }
}
assert resolver.retained_lkg_site('purstream', purstream_retained_cfg, purstream_history) == 'https://purstream.id'


# Discovery sources are not terminals, even when an official Telegram post names
# the hub itself with strong brand/address wording. This reproduces the
# 2026-09-01 Purstream contamination path exactly.
polluted_purstream_history = {
    'current': {
        'url': 'https://purstream.wiki',
        'host': 'purstream.wiki',
        'source_type': 'telegram_public',
        'source': 'https://t.me/s/purstreamm',
    }
}
assert resolver.retained_lkg_site(
    'purstream',
    purstream_retained_cfg,
    polluted_purstream_history,
) == 'https://purstream.id'

_original_telegram_links = resolver.telegram_links
try:
    resolver.telegram_links = lambda _document, _base: [{
        'url': 'https://purstream.wiki',
        'label': 'Purstream site officiel',
        'context': 'Purstream nouvelle adresse officielle',
        'message_id': 999,
        'document_index': 0,
    }]
    telegram_cfg = copy.deepcopy(hubs['purstream'])
    telegram_cfg['resolver'] = 'latest_telegram_domain'
    candidates, selected = resolver.choose_official(
        'purstream',
        telegram_cfg,
        'https://t.me/s/purstreamm',
        '<html></html>',
    )
    assert all(resolver.host(str(row.get('url') or '')) != 'purstream.wiki' for row in candidates)
    assert resolver.host(str(selected or '')) != 'purstream.wiki'
finally:
    resolver.telegram_links = _original_telegram_links

try:
    resolver.update_provider_patch(
        {'provider_patches': {'purstream': {}}},
        'purstream',
        purstream_retained_cfg,
        'https://purstream.wiki',
        None,
        {},
    )
except ValueError:
    pass
else:
    raise AssertionError('Purstream discovery hub must never be publishable as terminal')

# A successful fresh always replaces the current route. The former route is
# history only; it is never allowed to remain current after hub/direct moved.
fresh_history = {
    'current': {
        'url': 'https://old.example',
        'host': 'old.example',
        'source_type': 'history_lkg',
        'source': 'provider-domain-history.json',
    },
    'previous': [],
}
resolver.update_history_row(fresh_history, {
    'status': 'site_validated',
    'official_site': 'https://new.example',
    'selected_source_type': 'hub',
    'selected_source': 'https://hub.example/',
})
assert fresh_history['current']['url'] == 'https://new.example'
assert fresh_history['current']['source_type'] == 'hub'
assert fresh_history['current']['source'] == 'https://hub.example/'
assert fresh_history['previous'][0]['url'] == 'https://old.example'

direct_fresh_history = {
    'current': {
        'url': 'https://old-direct.example',
        'host': 'old-direct.example',
        'source_type': 'history_lkg',
        'source': 'provider-domain-history.json',
    },
    'previous': [],
}
resolver.update_history_row(direct_fresh_history, {
    'status': 'site_validated',
    'official_site': 'https://new-direct.example',
    'selected_source_type': 'curated_direct',
    'selected_source': 'provider-hubs.json',
})
assert direct_fresh_history['current']['url'] == 'https://new-direct.example'
assert direct_fresh_history['current']['source_type'] == 'curated_direct'
assert direct_fresh_history['previous'][0]['url'] == 'https://old-direct.example'

# A raw search result is never publication authority, but a same-brand search
# result that deterministically redirects may produce source_redirect evidence.
_original_search_urls = resolver.search_engine_urls
_original_fetch = resolver.fetch
try:
    search_fixture_url = "https://search.example/?q=demo"
    resolver.search_engine_urls = lambda _query: [("test", search_fixture_url)]
    def fake_search_redirect_fetch(url: str, timeout: float = 10.0):
        if url == search_fixture_url:
            return (200, url, '<a href="https://old.demo-provider.example/">Demo Provider</a>', {"Content-Type": "text/html"})
        if url == "https://old.demo-provider.example/":
            return (200, "https://demo-provider.example/", "<html></html>", {"Content-Type": "text/html"})
        raise AssertionError(url)
    resolver.fetch = fake_search_redirect_fetch
    found, observed = resolver.search_candidates(
        "demo-provider",
        {"aliases": ["demo-provider"], "blocked_hosts": []},
        "demo provider",
        0.2,
    )
finally:
    resolver.search_engine_urls = _original_search_urls
    resolver.fetch = _original_fetch
assert any(row.get("source_type") == "search" for row in found), found
redirect_rows = [row for row in found if row.get("source_type") == "source_redirect"]
assert redirect_rows and redirect_rows[0]["url"] == "https://demo-provider.example", found
assert any(row.get("search_result_probe") for row in observed), observed

# Rolling numeric address generations remain same-brand only when both sides
# share the same long stem and differ solely by a four-digit revision suffix.
versioned_cfg = {"aliases": ["1jour1film0626"], "blocked_hosts": []}
assert resolver.same_brand(
    "1jour1film0626",
    "https://1jour1film1126.shop/",
    versioned_cfg,
)
assert not resolver.same_brand(
    "1jour1film0626",
    "https://1jour1film9926.shop/",
    versioned_cfg,
)
for unsafe in (
    "https://cinesuper.lol/",
    "https://miaw.tv/",
    "https://fmhy.net/video",
):
    assert not resolver.same_brand("1jour1film0626", unsafe, versioned_cfg), unsafe

_original_fetch = resolver.fetch
try:
    def fake_versioned_direct_redirect(url: str, timeout: float = 10.0):
        assert url == "https://1jour1film0626.monster/"
        return (
            200,
            "https://1jour1film1126.shop/",
            "<html><title>1jour1film</title></html>",
            {"Content-Type": "text/html"},
        )
    resolver.fetch = fake_versioned_direct_redirect
    redirect_rows, redirect_observations = resolver._curated_direct_redirect_candidates(
        "1jour1film0626",
        {
            **versioned_cfg,
            "direct_authority": "explicit_current",
            "direct_candidates": ["https://1jour1film0626.monster/"],
        },
        [{
            "url": "https://1jour1film0626.monster/",
            "source_type": "curated_direct",
        }],
        0.2,
    )
finally:
    resolver.fetch = _original_fetch
assert redirect_rows and redirect_rows[0]["url"] == "https://1jour1film1126.shop", redirect_rows
assert redirect_rows[0]["source_type"] == "source_redirect", redirect_rows
assert redirect_observations and redirect_observations[0]["redirect_discovery"] is True

# Deep discovery uses Yandex first and DuckDuckGo as a bounded fallback.
engines = resolver.search_engine_urls('example provider')
yandex_url = urlparse(engines[0][1])
duckduckgo_url = urlparse(engines[1][1])
assert engines[0][0] == 'yandex' and yandex_url.hostname == 'yandex.com' and yandex_url.path.startswith('/search/')
assert engines[1][0] == 'duckduckgo' and duckduckgo_url.hostname == 'html.duckduckgo.com' and duckduckgo_url.path.startswith('/html/')

# Search-only discoveries require two consecutive confirmations, while a hub,
# Telegram or curated source can be accepted immediately.
history = {}
confirmed, detail = resolver._apply_confirmation(history, 'https://example.test', 'search', 2)
assert not confirmed and detail['observed'] == 1
confirmed, detail = resolver._apply_confirmation(history, 'https://example.test', 'search', 2)
assert confirmed and detail['observed'] == 2
confirmed, detail = resolver._apply_confirmation(history, 'https://example.test', 'hub', 2)
assert confirmed and detail['required'] == 1

registry = json.loads((ROOT / 'provider-hubs.json').read_text())
history_registry = json.loads((ROOT / 'provider-domain-history.json').read_text())

manifest_registry = json.loads((ROOT / 'manifest.json').read_text())
visible_ids = {
    str(row.get('id') or '').strip().casefold()
    for row in manifest_registry.get('scrapers') or []
    if isinstance(row, dict) and str(row.get('id') or '').strip()
}
registry_ids = {str(value).strip().casefold() for value in registry.get('providers') or {}}
missing_registry_ids = sorted(visible_ids - registry_ids)
# The sanitizer must be able to fill any historical gaps without granting
# direct/search authority to the auto-created rows.
san_spec = importlib.util.spec_from_file_location('hub_sanitizer', ROOT / 'scripts' / 'sanitize_provider_hub_registry.py')
san = importlib.util.module_from_spec(san_spec)
assert san_spec and san_spec.loader
san_spec.loader.exec_module(san)
registry_copy = copy.deepcopy(registry)
manifest_rows = {
    str(row.get('id') or '').strip().casefold(): row
    for row in manifest_registry.get('scrapers') or []
    if isinstance(row, dict) and str(row.get('id') or '').strip()
}
created = san.ensure_registry_coverage(registry_copy, manifest_rows)
assert sorted(created) == missing_registry_ids, (created, missing_registry_ids)
assert visible_ids <= {str(value).casefold() for value in registry_copy['providers']}, missing_registry_ids
for provider_id in created:
    generated = registry_copy['providers'][provider_id]
    assert generated['registry_state'] == 'unresolved', generated
    assert generated['legacy_search_refresh'] is False, generated
    assert generated['hub'] is None and generated['direct'] is None, generated
    assert generated['sources'] == [] and generated['search_queries'] == [], generated

# A manual lifecycle decision is stronger authority than a concrete forensic
# direct candidate. Sanitization must self-heal stale current authority without
# deleting the candidate that a later explicit requalification may inspect.
manual_off_registry = {
    'providers': {
        'showbox': {
            'id': 'showbox',
            'direct': 'https://www.showbox.media/',
            'direct_candidates': ['https://www.showbox.media/'],
            'allowed_terminal_hosts': ['showbox.media', 'www.showbox.media'],
            'activation_eligible': False,
            'manual_off_reason': 'manual_off_no_current_authority_search_only',
        }
    }
}
manual_clean, manual_changed = san.sanitize(copy.deepcopy(manual_off_registry), {'showbox'})
manual_row = manual_clean['providers']['showbox']
assert manual_changed == ['showbox'], manual_changed
assert manual_row['direct'] is None, manual_row
assert manual_row['direct_candidates'] == ['https://www.showbox.media/'], manual_row
assert manual_row['allowed_terminal_hosts'] == ['showbox.media', 'www.showbox.media'], manual_row
assert manual_row['manual_off_reason'] == 'manual_off_no_current_authority_search_only', manual_row

manual_clean_2, manual_changed_2 = san.sanitize(copy.deepcopy(manual_clean), {'showbox'})
assert manual_changed_2 == [], manual_changed_2
assert manual_clean_2['providers']['showbox']['direct'] is None, manual_clean_2

assert registry.get('schema_version', 0) >= 3
assert history_registry.get('schema_version') == 1

# Hub-backed history must preserve provenance, not freeze today's terminal URL.
# The terminal may rotate at any time; the configured hub remains authoritative.
for provider_id in ('flemmix', '1shows', 'allwish', 'cinefreak', 'moonflix', 'zinkmovies'):
    current = ((history_registry.get('providers') or {}).get(provider_id) or {}).get('current') or {}
    assert current.get('url'), (provider_id, current)
    assert resolver.same_brand(provider_id, str(current['url']), hubs[provider_id]), (provider_id, current)
    authoritative_sources = {
        str(source.get('url') or '').rstrip('/')
        for source in hubs[provider_id].get('sources') or []
        if source.get('type') in {'hub', 'telegram_public', 'redirect'} and source.get('url')
    }
    assert str(current.get('source') or '').rstrip('/') in authoritative_sources, (provider_id, current)
    assert current.get('source_type') in {'hub', 'telegram_public', 'redirect', 'curated_official_hub'}, (provider_id, current)

anidb_current = ((history_registry.get('providers') or {}).get('anidb') or {}).get('current') or {}
assert anidb_current.get('url') == 'https://anidb.pics', anidb_current
assert anidb_current.get('source_type') == 'curated_direct', anidb_current
assert anidb_current.get('source') == 'provider-hubs.json', anidb_current
assert resolver.host(hubs['anidb']['direct_fallback']) == 'anidb.pics', hubs['anidb']

assert hubs['animevostfr']['sources'][0]['type'] == 'redirect', hubs['animevostfr']
assert hubs['animevostfr']['sources'][0]['url'] == 'https://v2.animevostfr.org/', hubs['animevostfr']
assert 'animevostfr.org' in hubs['animevostfr']['allowed_terminal_hosts'], hubs['animevostfr']
assert hubs['moviesmod']['hub'] == 'https://modlist.in/?type=hollywood', hubs['moviesmod']
assert any(
    source.get('type') == 'hub' and source.get('url') == 'https://modlist.in/?type=hollywood'
    for source in hubs['moviesmod'].get('sources') or []
), hubs['moviesmod']

assert 'dahmermovies' not in registry['providers']
assert 'dahmermovies-tv' not in registry['providers']
raw = json.dumps(registry, ensure_ascii=False).casefold()
for private_note_fragment in ('recherche yandex', 'premier bloc button', 'lien sur "click here"'):
    assert private_note_fragment not in raw
for provider_id, row in registry['providers'].items():
    assert isinstance(row, dict), provider_id
    if row.get('registry_state') == 'unresolved':
        assert not row.get('hub') and not row.get('direct'), provider_id
        assert row.get('legacy_search_refresh') is not True, provider_id
    else:
        assert row.get('sources') or row.get('direct_candidates') or row.get('search_queries'), provider_id
    for source in row.get('sources') or []:
        assert source.get('type') in {'hub', 'telegram_public', 'redirect', 'search', 'upstream_provider'}, (provider_id, source)
        assert source.get('url') or source.get('query'), (provider_id, source)

sync = (ROOT / '.github' / 'workflows' / 'sync.yml').read_text()
domain_refresh = (ROOT / '.github' / 'workflows' / 'domain-refresh.yml').read_text()
# CORE Verify & Publish is validation/observation only. Authoritative
# domain mutation belongs exclusively to CORE Domain Refresh.
assert 'resolve_provider_hubs.py' in sync
assert '--mode deep' in sync
assert 'discover_candidates.py' not in sync
assert 'finalize_upstream_lkg.py' not in sync
assert '--apply' not in sync
assert '--apply' in domain_refresh, 'CORE Domain Refresh must apply validated route changes'
assert 'push origin HEAD:main' in domain_refresh and 'git commit' in domain_refresh
assert 'provider-domain-history.json' in domain_refresh
assert 'provider-overrides.json' in domain_refresh
assert 'git diff --exit-code' in domain_refresh
assert domain_refresh.count('gh workflow run sync.yml') == 1, 'route publication must trigger exactly one Provider Pipeline dispatch'
assert 'upload-artifact' in domain_refresh

print('provider hub registry tests passed')

# Security invariant: provider route state is a web/catalogue origin, never a
# downloadable executable, installer, disk image, archive, direct media or asset.
assert resolver.is_provider_terminal_site_url('https://provider.example/') is True
assert resolver.is_provider_terminal_site_url('https://provider.example/catalogue') is True
for unsafe in (
    'app.exe', 'setup.msi', 'bundle.msix', 'android.apk', 'android.xapk', 'ios.ipa',
    'mac.dmg', 'mac.pkg', 'linux.AppImage', 'linux.deb', 'linux.rpm',
    'disk.iso', 'disk.img', 'vm.vhdx', 'vm.qcow2', 'archive.zip', 'archive.7z',
    'script.ps1', 'script.sh', 'movie.m3u8', 'movie.mp4', 'logo.png', 'doc.pdf',
):
    assert resolver.is_provider_terminal_site_url('https://provider.example/' + unsafe) is False, unsafe
assert resolver.is_forbidden_terminal_content_type('application/octet-stream') is True
assert resolver.is_forbidden_terminal_content_type('application/vnd.android.package-archive') is True
assert resolver.is_forbidden_terminal_content_type('video/mp4') is True
assert resolver.is_forbidden_terminal_content_type('text/html; charset=utf-8') is False

stable_history = {
    'current': {
        'url': 'https://stable.example',
        'host': 'stable.example',
        'validated_at': '2026-08-30T12:00:00+00:00',
        'source_type': 'hub',
        'source': 'https://hub.example/',
    },
    'previous': [],
}
resolver.update_history_row(stable_history, {
    'status': 'site_validated',
    'official_site': 'https://stable.example',
    'selected_source_type': 'hub',
    'selected_source': 'https://hub.example/',
})
assert stable_history['current']['validated_at'] == '2026-08-30T12:00:00+00:00'

unsafe_config = {
    'provider_patches': {
        'demo': {
            'official_site': 'https://download.demo.example/app.apk',
            'replacements': {'demo.example': 'download.demo.example'},
            'runtime_domain_replacements': {'demo.example': 'download.demo.example'},
        }
    }
}
unsafe_hubs = {
    'demo': {
        'direct_candidates': ['https://demo.example/'],
    }
}
unsafe_history = {
    'demo': {
        'current': {
            'url': 'https://download.demo.example/app.apk',
            'host': 'download.demo.example',
            'source_type': 'history_lkg',
            'source': 'provider-domain-history.json',
        },
        'previous': [],
    }
}
sanitized = resolver.sanitize_unsafe_published_routes(unsafe_config, unsafe_hubs, unsafe_history)
assert sanitized and sanitized[0]['provider_id'] == 'demo'
assert unsafe_config['provider_patches']['demo']['official_site'] == 'https://demo.example'
assert unsafe_config['provider_patches']['demo']['replacements'] == {}
assert unsafe_config['provider_patches']['demo']['runtime_domain_replacements'] == {}
assert unsafe_history['demo']['current']['url'] == 'https://demo.example'
assert unsafe_history['demo']['current']['source_type'] == 'curated_direct'

print('unsafe terminal payloads must never become provider origins')


# DNS suffix filters must respect label boundaries.  In particular,
# kehflix.com must never be mistaken for x.com merely because its hostname ends
# with the same characters.
assert resolver.host_matches_suffixes('x.com', resolver.SOCIAL_HOST_SUFFIXES)
assert resolver.host_matches_suffixes('mobile.x.com', resolver.SOCIAL_HOST_SUFFIXES)
assert not resolver.host_matches_suffixes('kehflix.com', resolver.SOCIAL_HOST_SUFFIXES)
assert not resolver.host_matches_suffixes('nottelegram.me', ('telegram.me',))
assert resolver.host_matches_suffixes('sub.telegram.me', ('telegram.me',))
assert resolver.compact('Accès principal · Adresse vérifiée') == 'accesprincipaladresseverifiee'

# HTML-card authority regression from real Kehflix hub markup: the resolver must
# use nearby card semantics, not only the anchor text "Entrer".
kehflix_html = r'''
<div class="glass edge-light rounded-panel overflow-hidden">
  <div class="flex-1 p-6 sm:p-8">
    <span>Accès principal</span>
    <p>kehflix.com</p>
    <p>Adresse vérifiée · en ligne</p>
    <p>Redirection en pause — entre quand tu veux.</p>
  </div>
  <a href="https://kehflix.com" class="btn-primary">Entrer</a>
</div>
<div class="rounded-panel">
  <span>Backup miroir</span>
  <a href="https://kehflix.lol">Entrer</a>
</div>
'''
kehflix_cfg = {
    'hub': 'https://kehflix.wiki/',
    'aliases': ['kehflix'],
    'resolver': 'official_outbound',
    'official_link_labels': ['Entrer', 'Accès principal', 'Adresse vérifiée'],
    'allowed_terminal_hosts': ['kehflix.com', 'kehflix.lol'],
    'sources': [{'type': 'hub', 'url': 'https://kehflix.wiki/', 'priority': 120}],
}
kehflix_candidates, kehflix_selected = resolver.choose_official(
    'kehflix', kehflix_cfg, 'https://kehflix.wiki/', kehflix_html
)
assert kehflix_selected == 'https://kehflix.com', kehflix_candidates
assert kehflix_candidates[0]['url'] == 'https://kehflix.com', kehflix_candidates
assert 'accesprincipal' in resolver.compact(kehflix_candidates[0]['label'])
assert 'adresseverifiee' in resolver.compact(kehflix_candidates[0]['label'])
assert int(kehflix_candidates[0]['score']) > int(kehflix_candidates[-1]['score'])
kehflix_backup = next(row for row in kehflix_candidates if row['url'] == 'https://kehflix.lol')
backup_label = resolver.compact(kehflix_backup['label'])
assert 'principal' not in backup_label, kehflix_candidates
assert 'adresseverifiee' not in backup_label, kehflix_candidates

# Registry merge must preserve explicit current-terminal authority fields.
merged_kehflix = resolver.merge_hub_registry({
    'official_domain_hubs': {
        'kehflix': {
            'hub': 'https://kehflix.wiki/',
            'direct': 'https://kehflix.lol/',
            'direct_fallback': 'https://kehflix.lol/',
            'direct_candidates': ['https://kehflix.lol/'],
            'allowed_terminal_hosts': ['kehflix.lol'],
        },
    },
})['kehflix']
assert merged_kehflix['direct'] == 'https://kehflix.com/', merged_kehflix
assert merged_kehflix['direct_fallback'] == 'https://kehflix.com/', merged_kehflix
assert merged_kehflix['direct_candidates'][0] == 'https://kehflix.com/', merged_kehflix
assert 'kehflix.lol' not in merged_kehflix['allowed_terminal_hosts'], merged_kehflix
assert merged_kehflix['direct_authority'] == 'explicit_current', merged_kehflix
assert merged_kehflix['direct_authority_source'] == 'user-confirmed-official-hub-current-address', merged_kehflix


# CURRENT_MULTI_HUB_FALLBACKS_20261117
# Current sources revalidated from operator/network address surfaces. They remain
# discovery-only; every terminal still passes same-brand + runtime validation.
mugi_sources = hubs['mugiwarastream'].get('sources') or []
assert any(
    row.get('type') == 'hub'
    and row.get('url') == 'https://status.mugiwara-no-streaming.com/'
    and row.get('role') == 'primary'
    and row.get('resolver') == 'official_outbound'
    for row in mugi_sources
), mugi_sources
assert any(
    row.get('url') == 'https://streaminganime.fr/site/10/mugiwara-no-streaming'
    and row.get('role') == 'supplementary'
    for row in mugi_sources
), mugi_sources

flixnetwork_html = '''
<a href="https://67movies.gd/">67Movies</a>
<a href="https://corsflix.gd/">CorsFlix</a>
<a href="https://primewire.gd/">PrimeWire</a>
<a href="https://shuttletv.gd/">ShuttleTV</a>
<a href="https://unrelated.example/">Unrelated</a>
'''
for provider_id, expected_host in (
    ('67movies', '67movies.gd'),
    ('corsflix', 'corsflix.gd'),
    ('primewire', 'primewire.gd'),
    ('shuttletv', 'shuttletv.gd'),
):
    source_rows = hubs[provider_id].get('sources') or []
    assert any(
        row.get('type') == 'hub'
        and row.get('url') == 'https://flixnetwork.is/'
        and row.get('role') == 'fallback'
        and row.get('resolver') == 'service_catalogue'
        for row in source_rows
    ), (provider_id, source_rows)
    cfg = copy.deepcopy(hubs[provider_id])
    cfg['resolver'] = 'service_catalogue'
    candidates, preferred = resolver.choose_official(
        provider_id, cfg, 'https://flixnetwork.is/', flixnetwork_html
    )
    # A still-usable curated direct remains preferred. The catalogue is a
    # fallback candidate, not authority to churn a healthy address.
    assert preferred and resolver.host(preferred) == resolver.host(hubs[provider_id]['direct']), (
        provider_id, preferred, candidates
    )
    assert any(resolver.host(str(row.get('url') or '')) == expected_host for row in candidates), (
        provider_id, expected_host, candidates
    )
    fallback_cfg = copy.deepcopy(cfg)
    fallback_cfg['direct_candidates'] = []
    fallback_cfg.pop('direct_fallback', None)
    fallback_cfg['direct'] = None
    fallback_candidates, fallback_preferred = resolver.choose_official(
        provider_id, fallback_cfg, 'https://flixnetwork.is/', flixnetwork_html
    )
    assert fallback_preferred and resolver.host(fallback_preferred) == expected_host, (
        provider_id, fallback_preferred, fallback_candidates
    )
    assert all(resolver.host(str(row.get('url') or '')) != 'unrelated.example' for row in fallback_candidates)

print("current multi-hub fallback registry contract passed")


# CORSFLIX_GLOBAL_INVENTORY_SOURCE_AUTHORITY_V1
# The September global workbook identifies two *directories*, not a provider-
# executable origin. Do not silently substitute either directory for CorsFlix,
# or confuse the historical /movies/969681 case with the official watch hub.
corsflix_registry = raw_registry['providers']['corsflix']
corsflix_inventory_sources = {
    row.get('url'): row
    for row in corsflix_registry.get('sources') or []
    if isinstance(row, dict)
}
for inventory_directory in (
    'https://github.com/fmhy/FMHY/wiki/Streaming',
    'https://linkmap.in/',
):
    row = corsflix_inventory_sources[inventory_directory]
    assert row['type'] == 'hub' and row['role'] == 'supplementary', row
    assert resolver.source_role_is_supplementary(row), row
    assert row['resolver'] == 'alias_outbound', row
    assert 'DIRECTORY' in row['purpose'], row
assert corsflix_registry['hub'] is None, corsflix_registry
assert corsflix_registry['direct_candidates'][0].rstrip('/') == 'https://watch.corsflix.net'
assert any(
    (source.get('role') == 'fallback' and source.get('url') == 'https://flixnetwork.is/')
    for source in corsflix_registry['sources']
)
assert not any(
    item in (corsflix_registry.get('direct_candidates') or [])
    for item in corsflix_inventory_sources
    if item in (
        'https://github.com/fmhy/FMHY/wiki/Streaming',
        'https://linkmap.in/',
    )
), corsflix_registry['direct_candidates']
print('Corsflix FMHY/LinkMap directory provenance and watch terminal separation passed')
