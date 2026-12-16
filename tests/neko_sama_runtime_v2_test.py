#!/usr/bin/env python3
from __future__ import annotations

import sys
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "provider_patches"))

import neko_sama_runtime_v1 as neko

wrapper = neko._neko_wrapper()
assert neko.CONTRACT_MARKER in wrapper
assert 'indexOf("eplister")' in wrapper
assert 'server-group' in wrapper
assert 'player-iframe' in wrapper
assert '/?s=' in wrapper
assert 'nekoFollowHub' in wrapper
assert 'saison|saga' in wrapper
assert wrapper.count('async function neko(meta)') == 1
assert wrapper.count('function fullEpisodes(html)') == 1

# Regex alternatives must share their leading anchor. An injected label such
# as 'UNTRUSTED FRENCH' must not be interpreted as a confirmed VF selection.
secure_label=r'language=/^(?:VF|FRENCH)\b/.test(label)?"VF":"VOSTFR"'
assert secure_label in wrapper
assert r'/^VF\b|FRENCH/' not in wrapper
assert r'/SUB|VOSTFR/' not in wrapper
check_js=r"""const assert=require('node:assert/strict');
const classify=(label)=>/^(?:VF|FRENCH)\b/.test(label)?'VF':'VOSTFR';
for(const value of ['VF','VF HD','FRENCH','FRENCH AUDIO'])
 assert.equal(classify(value),'VF',value);
for(const value of ['VOSTFR','SUB','UNTRUSTED FRENCH','ENGLISH FRENCH','FAKEVF'])
 assert.equal(classify(value),'VOSTFR',value);"""
run=subprocess.run(["node","-e",check_js],capture_output=True,text=True,timeout=10)
assert run.returncode==0,run.stderr

assert 'NIAKVIO_ANIME_CATALOGUE_SOURCE_TITLE_GATE_V1' in wrapper
assert 'catalogueSourceTitle(h,meta.aliases)' in wrapper
assert 'nekoCandidateScore(u,title,meta.season)<65' in wrapper
assert 'nekoSeasonCompatible(u,meta.season)' in wrapper
assert 'nekoFollowHub(u,h,meta)' in wrapper
assert 'NIAKVIO_ANIME_CATALOGUE_OWN_ORIGIN_V2' in wrapper
assert 'if(!u||!catalogueOwnedPath(u)||seen[u])continue' in wrapper
assert 'if(catalogueOwnedPath(u))' in wrapper
assert 'u.indexOf("animes-sama.su")' not in wrapper

print('neko-sama v2 search/season/eplister and source-title identity contract passed')
