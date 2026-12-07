#!/usr/bin/env python3
"""Movie/tv/anime repair proof must use its actual immutable media fixtures."""
import copy
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import evaluate_brain_llm_force_candidates as verify

manifest = verify.load(ROOT / 'manifest.json')
rows = {verify.canon(row.get('id')):row for row in manifest.get('scrapers') or [] if isinstance(row,dict)}
def canonical_types(row):
    types = row.get('canonicalSupportedTypes')
    if not isinstance(types,list) or not types:
        types = row.get('supportedTypes') or []
    return {str(value).strip().casefold() for value in types}

def active_provider(types):
    selected = sorted(
        key for key,row in rows.items()
        if row.get('enabled') is True and canonical_types(row)==set(types)
    )
    assert selected, ('no-active-provider-for-fixture-contract', types)
    return selected[0]

# Tests select a live provider with the precise semantic category contract, not
# a historic hard-coded source that may have been withdrawn by lifecycle.
anime_id = active_provider({'anime'})
movie_tv_id = active_provider({'movie','tv'})
# Current truthful production may have no movie-only provider. The fixture
# contract must follow an actually active provider rather than forcing lifecycle
# to keep a category-shape solely for this test.
movie_id = movie_tv_id
movie=verify.strict_repair_fixture_contract(movie_id)
assert {'movie','tv'} == {key[0] for key in movie}, movie
assert ('movie','157336') in movie, movie
assert {'anime'} == {key[0] for key in verify.strict_repair_fixture_contract(anime_id)}
assert {'movie','tv'} == {key[0] for key in verify.strict_repair_fixture_contract(movie_tv_id)}

# The Force sandbox stages the Global+France union, so the strict category
# gate must recognize a France-only *published* provider without widening
# Global or manufacturing an anime/live-action fixture. A disabled VF entry
# and conflicting Global/VF publication must both fail closed.
with tempfile.TemporaryDirectory() as directory:
    temp=Path(directory)
    (temp/'providers').mkdir()
    (temp/'vf').mkdir()
    (temp/'providers/france.js').write_text('/* provider fixture */', encoding='utf-8')
    (temp/'health-config.json').write_text(
        (ROOT/'health-config.json').read_text(encoding='utf-8'),
        encoding='utf-8'
    )
    (temp/'manifest.json').write_text('{"scrapers":[]}', encoding='utf-8')
    france_row={'id':'VF-ONLY', 'enabled':True,
                'filename':'../providers/france.js',
                'supportedTypes':['movie','tv']}
    vf=temp/'vf/manifest.json'
    vf.write_text(__import__('json').dumps({'scrapers':[france_row]}), encoding='utf-8')
    with patch.object(verify,'ROOT',temp):
        france_fixtures=verify.strict_repair_fixture_contract('vf-only')
        assert {category for category,_id in france_fixtures}=={'movie','tv'}
        assert ('movie','157336') in france_fixtures
        assert ('tv','1396') in france_fixtures
        vf.write_text(__import__('json').dumps({'scrapers':[
            {**france_row,'enabled':False}
        ]}), encoding='utf-8')
        try:
            verify.strict_repair_fixture_contract('vf-only')
        except ValueError as exc:
            assert str(exc)=='decoded_repair_provider_manifest_contract',exc
        else:
            raise AssertionError('disabled France-only provider got decoded authority')
        vf.write_text(__import__('json').dumps({'scrapers':[france_row]}), encoding='utf-8')
        (temp/'manifest.json').write_text(__import__('json').dumps({'scrapers':[{
            **france_row, 'filename':'providers/global-other.js'
        }]}), encoding='utf-8')
        try:
            verify.strict_repair_fixture_contract('vf-only')
        except ValueError as exc:
            assert str(exc)=='decoded_repair_provider_manifest_contract',exc
        else:
            raise AssertionError('conflicting Global/France assets admitted')

# A disabled row must never be accepted as a newly repaired active provider,
# even if old fixtures, terminal URLs or historical proofs exist.
for provider,row in rows.items():
    if row.get('enabled') is False:
        try:
            verify.strict_repair_fixture_contract(provider)
        except ValueError as exc:
            assert str(exc) == 'decoded_repair_provider_manifest_contract', (provider,exc)
        else:
            raise AssertionError(('disabled-provider-accepted-for-decoded-repair',provider))

# Anime-to-TV transport aliases are not a license to decode live-action TV.
with patch.dict(os.environ, {'NIAKVIO_REQUIRE_DECODE_PROOF':'1'}):
    anime_expected=verify.strict_repair_fixture_contract(anime_id)
    assert {key[0] for key in anime_expected}=={'anime'}
assert len(verify.strict_repair_fixture_contract(None))==2
assert {key[1] for key in verify.strict_repair_fixture_contract(None)}=={'95479','280049'}

def observation(spec,category, probes=()):
    fixture={**copy.deepcopy(spec),'category':category}
    count=len(probes)
    return {'fixture':fixture,'status':'healthy' if count else 'no_streams',
            'streams_returned':count,'streams_playable':count,
            'streams_probed':count,'identity_verified_streams':count,
            'identity_unverified_streams':0,
            'identity_contradiction_count':0,'duration_identity_mismatch_count':0,
            'host_results':list(probes)}

key, spec=next((item for item in movie.items() if item[0][0]=='movie'))

def decoded_probe(fixture):
    expected=round(fixture['expectedDurationMinutes']*60)
    return {
        'host':'media.example.org','http_status':200,'kind':'hls',
        'bytes_sampled':4096,'playback_verified':True,'payload_verified':True,
        'direct_signature_verified':False,'variant_reachable':True,
        'segment_reachable':True,'audio_manifest_reachable':True,
        'audio_segment_reachable':True,'duration_identity_authoritative':True,
        'duration_identity_mismatch':False,'short_vod_preview':False,
        'media_duration_seconds':expected,'expected_duration_seconds':expected,
        'content_identity_status':'match','content_identity_reason':'fixture_duration_match',
        'media_decode':{'attempted':True,'outcome':'decoded','framesDecoded':1},
    }

probe=decoded_probe(spec)
before={'tests':[observation(fixture,fixture_key[0]) for fixture_key,fixture in movie.items()]}
after={'tests':[observation(fixture,fixture_key[0],[decoded_probe(fixture)])
                for fixture_key,fixture in movie.items()]}
with patch.dict(os.environ,{'NIAKVIO_REQUIRE_DECODE_PROOF':'1'}):
    ok, reason, facts=verify.decoded_repair_gate(before,after,movie_id)
    assert ok and reason=='decoded_repair_fixture_improvement',(reason,facts)
    assert set(facts['improvedFixtures'])=={row['label'] for row in movie.values()}
    assert not facts['unresolvedFixtures']
    # A URL which was counted "playable" without strict terminal decode is
    # not a decoded control. Genuine decoding of that same URL is a new proof.
    opaque_before=copy.deepcopy(after)
    opaque_before['tests'][0]['host_results'][0]['media_decode']=None
    gained, gained_reason, gained_facts=verify.decoded_repair_gate(opaque_before,after,movie_id)
    assert gained and gained_reason=='decoded_repair_fixture_improvement',(gained_reason,gained_facts)
    assert gained_facts['improvedFixtures']==[spec['label']]
    assert verify.decoded_repair_gate(before,after)[1]=='decoded_repair_fixture_contract'
    wrong=copy.deepcopy(after)
    wrong['tests'][0]['fixture']['tmdbId']='95479'
    assert verify.decoded_repair_gate(before,wrong,movie_id)[1]=='decoded_repair_fixture_contract'
    wrong=copy.deepcopy(after)
    wrong['tests'][0]['fixture']['expectedDurationMinutes']=24
    assert verify.decoded_repair_gate(before,wrong,movie_id)[1]=='decoded_repair_fixture_contract'
    short=copy.deepcopy(after)
    for row in short['tests']:
        row['host_results'][0]['media_duration_seconds']=1
    assert verify.decoded_repair_gate(before,short,movie_id)[1]=='decoded_repair_no_new_fixture_control'
    wrong=copy.deepcopy(after)
    for row in wrong['tests']:
        row['host_results'][0]['media_decode']=None
    assert verify.decoded_repair_gate(before,wrong,movie_id)[1]=='decoded_repair_no_new_fixture_control'

    configs=[]
    def fake_health(**options):
        configs.append(verify.load(options['health_config']))
        return {'results':[]}
    with tempfile.TemporaryDirectory() as directory,patch.object(verify.deep,'run_health',side_effect=fake_health):
        root=Path(directory)
        verify.health_provider(root/'baseline',root/'before', movie_id)
        verify.health_provider(root/'candidate',root/'after',movie_id)
    # Brain evidence must not silently erase the trusted movie and TV identities.
    # A provider/candidate cannot substitute an unregistered TMDB/episode ID.
    movie_summary=verify.fixture_summary({'tests':[observation(spec,'movie')]})
    assert movie_summary[0]['tmdbId']=='157336',movie_summary
    tv_spec=next(f for f in verify.load(ROOT/'health-config.json')['fixtures']['tv']
                 if f['tmdbId']=='1396')
    tv_summary=verify.fixture_summary({'tests':[observation(tv_spec,'tv')]})
    assert tv_summary[0]['tmdbId']=='1396',tv_summary
    assert tv_summary[0]['season']==1 and tv_summary[0]['episode']==1
    # The first evidence pass can have no decoded media at all; it still must
    # carry trusted work identity, not erase the TMDB coordinates.
    with patch.dict(os.environ, {'NIAKVIO_REQUIRE_DECODE_PROOF':'0'}):
        undecoded_summary=verify.fixture_summary({'tests':[observation(tv_spec,'tv')]})
    assert undecoded_summary[0]['tmdbId']=='1396',undecoded_summary
    assert undecoded_summary[0]['season']==1
    assert undecoded_summary[0]['episode']==1
    assert 'decodedMediaControls' not in undecoded_summary[0]
    anime_spec=next(f for f in verify.load(ROOT/'health-config.json')['fixtures']['anime']
                    if f['tmdbId']=='95479')
    anime_summary=verify.fixture_summary({'tests':[observation(anime_spec,'anime')]})
    assert anime_summary[0]['tmdbId']=='95479',anime_summary
    forged=copy.deepcopy(tv_spec)
    forged['tmdbId']='999999999'
    wrong_summary=verify.fixture_summary({'tests':[observation(forged,'tv')]})
    assert wrong_summary[0]['tmdbId']==''
    assert wrong_summary[0]['season'] is None and wrong_summary[0]['episode'] is None
    season_spoof=copy.deepcopy(tv_spec)
    season_spoof['season']=0
    wrong_summary=verify.fixture_summary({'tests':[observation(season_spoof,'tv')]})
    assert wrong_summary[0]['tmdbId']=='' and wrong_summary[0]['episode'] is None
    # A forged label/duration or decoder probe must never become a trusted
    # film/episode identity or proof in the Brain observation context.
    changed_label=copy.deepcopy(tv_spec)
    changed_label['label']='An unrelated special'
    label_summary=verify.fixture_summary({'tests':[observation(changed_label,'tv')]})
    assert label_summary[0]['tmdbId']=='' and 'expectedDurationSeconds' not in label_summary[0]
    changed_duration=copy.deepcopy(tv_spec)
    changed_duration['expectedDurationMinutes']=24
    duration_summary=verify.fixture_summary({'tests':[observation(changed_duration,'tv')]})
    assert duration_summary[0]['tmdbId']=='' and 'expectedDurationSeconds' not in duration_summary[0]
    wrong_decoded=verify.fixture_summary({'tests':[observation(changed_duration,'tv',[probe])]})
    assert wrong_decoded[0]['decodedMediaControls']==0 and wrong_decoded[0]['decodedMediaProbes']==[]
    assert configs[0]==configs[1]
    required_by_category={}
    for (category,_tmdb),fixture in movie.items():
        required_by_category.setdefault(category,[]).append(str(fixture['tmdbId']))
    for category in ('movie','tv','anime','anime_movie'):
        actual_ids=[str(x['tmdbId']) for x in configs[0]['fixtures'].get(category,[])]
        assert actual_ids==required_by_category.get(category,[]),(category,actual_ids,required_by_category)
    assert configs[0]['modes']['deep']['verify_media_decode'] is True

print('BRAIN_CATEGORY_STRICT_DECODE_OK movie fixture baseline/candidate exact + no regression')
