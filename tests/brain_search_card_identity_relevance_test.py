#!/usr/bin/env python3
"""Source-owned search card ranking: avoid unrelated media on opaque URLs.

Proof is a generated JS executable on synthetic pages, not third-party playback.
Title-in-link is a bounded confidence gate; unlabelled pages keep the old fallback.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "brain_search_card_identity", ROOT / "scripts/adaptive_runtime/runtime_recovery_generator.py"
)
assert spec and spec.loader
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)
parent = "module.exports={getStreams:async function(){return []}};\n"
runner = r"""
const vm = require('vm'), fs = require('fs'), source = fs.readFileSync(process.argv[2], 'utf8');
const mode = process.argv[3], calls = [];
function response(url,type,body,status=200){
  return {ok:status>=200&&status<300,status,url,
    headers:{get:key=>String(key).toLowerCase()==='content-type'?type:null,getSetCookie:()=>[]},
    text:async()=>String(body),json:async()=>JSON.parse(String(body)),
    clone(){return response(url,type,body,status)}};
}
const pages={
  blocked_media_host:'<a href="/watch/right">Synthetic Movie 2020</a>',
  matched:'<a href="/watch/other">Other Film 2020</a>'+
          '<a href="/watch/right">Synthetic Movie 2020</a>',
  year:'<a href="/watch/other">Synthetic Movie 2017</a>'+
       '<a href="/watch/right">Synthetic Movie 2020</a>',
  fallback:'<a href="/watch/right">Watch now</a>',
  wrongtitle:'<a href="/watch/other">Different Film 2020</a>',
  wrongyear:'<a href="/watch/other">Synthetic Movie 2017</a>',
  navigation:'<a href="/news/2021">2021 press updates</a>'+
             '<a href="/watch/right">Watch now</a>',
  mixed:'<a href="/watch/other">Another Film 2020</a>'+
        '<a href="/watch/right">Watch now</a>',
  wrong_episode_tv:'<a href="/watch/series-s1-ep2">Synthetic Movie</a>',
  correct_episode_tv:'<a href="/watch/series-s1-ep2">Synthetic Movie</a>'+
                     '<a href="/watch/series-s1-ep3">Synthetic Movie</a>',
  wrong_episode_anime:'<a href="/watch/series-s1-ep2">Synthetic Movie</a>',
  correct_episode_anime:'<a href="/watch/series-s1-ep2">Synthetic Movie</a>'+
                        '<a href="/watch/series-s1-ep3">Synthetic Movie</a>'
};
if(!pages[mode])throw Error('invalid fixture scenario');
const sandbox={module:{exports:{}},exports:{},URL,URLSearchParams,AbortController,
  setTimeout,clearTimeout,
  fetch:async(input,init={})=>{
    const url=String(input);calls.push(url);
    if(calls.length>100)throw Error('unbounded fetch');
    if(url.includes('api.themoviedb.org'))return response(url,'application/json',
      '{"title":"Synthetic Movie","original_title":"Synthetic Movie","release_date":"2020-03-01","name":"Synthetic Movie","original_name":"Synthetic Movie","first_air_date":"2020-03-01"}');
    if(url.startsWith('https://provider.example/?s='))
      return response(url,'text/html',pages[mode]);
    if(url==='https://provider.example/watch/other')
      return response(url,'text/html','<video src="https://media.fixture.example/other.mp4"></video>');
    if(url==='https://provider.example/watch/right')
      return response(url,'text/html',mode==='blocked_media_host'
        ?'<video src="https://media.fixture.invalid/right.mp4"></video>'
        :'<video src="https://media.fixture.example/right.mp4"></video>');
    if(url==='https://provider.example/watch/series-s1-ep2')
      return response(url,'text/html','<video src="https://media.fixture.example/other.mp4"></video>');
    if(url==='https://provider.example/watch/series-s1-ep3')
      return response(url,'text/html','<video src="https://media.fixture.example/right.mp4"></video>');
    return response(url,'text/html','not found',404);
  }};
sandbox.globalThis=sandbox;
vm.runInNewContext(source,sandbox,{timeout:5000});
if(typeof sandbox.module.exports.getStreams!=='function')throw Error('missing generated getStreams');
const episodic=mode.indexOf('episode')>=0;
const mediaType=mode.endsWith('_anime')?'anime':episodic?'tv':'movie';
sandbox.module.exports.getStreams({tmdbId:'101',mediaType,
 title:'Synthetic Movie',year:2020,season:1,episode:3}).then(rows=>{
  process.stdout.write(JSON.stringify({rows,calls}));
}).catch(e=>{process.stderr.write(String(e.stack||e));process.exit(1)});
"""
for strategy in ("search_contract_inference_v1", "external_player_script_request_bootstrap_v1"):
    source = generator.apply(parent, options={
        "provider_name":"Synthetic",
        "base_url":"https://provider.example",
        "types":["movie","tv","anime"],
        "search_paths":["/?s={query}"],
        "direct_paths":[],
        "request_recipes":[],
        "new_strategy_id":strategy,
        "max_pages":8,"max_embeds":6,"max_depth":4,
        "alias_search":False,"timeout_ms":1800,
    })
    assert "function contextualSearchUrls(" in source
    with tempfile.TemporaryDirectory(prefix="brain-search-identity-") as td:
        path=Path(td)
        generated=path/"provider.cjs"
        script=path/"runner.cjs"
        generated.write_text(source,encoding="utf-8")
        script.write_text(runner,encoding="utf-8")
        check=subprocess.run(["node","--check",str(generated)],
                             text=True,capture_output=True,timeout=20)
        assert check.returncode==0,check.stderr
        for mode in ("matched","year","fallback","navigation","wrongtitle","wrongyear","mixed","wrong_episode_tv","correct_episode_tv","wrong_episode_anime","correct_episode_anime","blocked_media_host"):
            run=subprocess.run(["node",str(script),str(generated),mode],
                               text=True,capture_output=True,timeout=35)
            assert run.returncode==0,(strategy,mode,run.stderr[:900])
            result=json.loads(run.stdout)
            urls=[row.get("url") for row in result["rows"]]
            expected=[] if mode in {"wrongtitle","wrongyear","mixed","wrong_episode_tv","wrong_episode_anime","blocked_media_host"} else ["https://media.fixture.example/right.mp4"]
            assert urls==expected, (
                strategy,mode,urls,result["calls"]
            )
            if "episode" in mode:
                assert ("https://provider.example/watch/series-s1-ep3" in result["calls"]) == bool(expected), (strategy,mode,result["calls"])
                assert "https://provider.example/watch/series-s1-ep2" not in result["calls"], (strategy,mode,result["calls"])
            else:
                assert ("https://provider.example/watch/right" in result["calls"]) == (bool(expected) or mode == "blocked_media_host")
            assert "https://provider.example/watch/other" not in result["calls"], (
                strategy,mode,result["calls"]
            )
print("FIELD_BRAIN_SEARCH_CARD_IDENTITY guarded_unrelated_title=true "+"wrong_episode_tv_anime_blocks_generic_fallback=true "+"contradicting_title_blocks_generic_fallback=true "+"contradicting_year_blocks_generic_fallback=true "+"unlabelled_fallback_preserved=true "
      "mismatched_year_rejected=true unlabelled_fallback_preserved=true "
      "source_executors=2 generated_compiled_executed=true invalid_media_host_blocked=true "
      "native_playback=false production_repairs=0")
