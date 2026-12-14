#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

# Generated JS can exceed Linux MAX_ARG_STRLEN (128 KiB): pass exact bytes by file.
def _node_source_path(directory, source: str) -> str:
    path = Path(directory) / "generated-program.cjs"
    path.write_text(source, encoding="utf-8")
    return str(path)


ROOT = Path(__file__).resolve().parents[1]
script = ROOT / "scripts" / "provider_patches" / "adaptive_runtime_recovery_v5.py"
spec = importlib.util.spec_from_file_location("adaptive_request_recipe_v5", script)
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)

options = {
    "provider_name": "Recipe Demo",
    "base_url": "https://demo.example",
    "types": ["movie"],
    "request_recipes": [{
        "route": "/engine/ajax/search.php",
        "origin": "https://demo.example",
        "role": "search",
        "method": "POST",
        "bodyKind": "form",
        "body": {"query": "{query}", "page": "1"},
        "headerNames": ["accept", "accept-language", "content-type", "referer", "origin", "user-agent"],
        "response": "html-or-text",
        "semanticType": "movie",
        "streamProof": True,
        "executable": True,
        "source": "provider-experience",
    }],
    "search_paths": [],
    "direct_paths": [],
    "max_pages": 8,
    "max_embeds": 8,
    "max_depth": 4,
    "user_agent": "NiakVIO-Recipe-Test/1.0",
}
source = module.apply(
    'module.exports={getStreams:async function(){return []}};\n',
    options=options,
)
assert "NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5" in source
assert "function requestRecipe(" in source
assert '"method":"POST"' in source
assert '"bodyKind":"form"' in source

binding_options = {
    **options,
    "request_recipes": [
        *options["request_recipes"],
        {
            "route": "/api/source/{binding:id}",
            "origin": "https://demo.example",
            "role": "source",
            "method": "GET",
            "response": "json",
            "semanticType": "movie",
            "requiredBindings": ["id"],
            "streamProof": True,
            "executable": True,
            "source": "provider-experience",
        },
    ],
}
binding_source = module.apply(
    'module.exports={getStreams:async function(){return []}};\n',
    options=binding_options,
)

runner = r"""
const vm=require('vm');
const src=require('fs').readFileSync(process.argv[2],'utf8'),scenario=process.argv[3]||'html',calls=[];
function H(type){return {get:(key)=>{key=String(key).toLowerCase();if(key==='content-type')return type;if(key==='content-disposition')return null;if(key==='set-cookie')return null;return null},getSetCookie:()=>[]}}
function R(url,type,body){return {ok:true,status:200,url,headers:H(type),text:async()=>String(body||''),json:async()=>JSON.parse(String(body||'{}'))}}
const sandbox={
  module:{exports:{}},exports:{},URL,AbortController,setTimeout,clearTimeout,Uint8Array,
  fetch:async(input,init={})=>{
    const url=String(input),method=String(init.method||'GET').toUpperCase(),body=String(init.body||'');
    calls.push({url,method,body,headers:init.headers||{}});
    if(url==='https://demo.example/engine/ajax/search.php'){
      if(method!=='POST') throw new Error('search was not POST');
      if(body!=='query=Fixture%20Movie&page=1') throw new Error('unexpected form body '+body);
      if(scenario==='html_wrong_id')return R(url,'text/html','<a data-id="sequel42" href="/catalog/sequel42">Fixture Movie 2</a>');
      if(scenario==='html_mixed_id')return R(url,'text/html',
        '<a data-id="sequel42" href="/catalog/sequel42">Fixture Movie 2</a>'+
        '<a data-id="right42" href="/catalog/right42">Fixture Movie (2020)</a>');
      if(scenario==='html_unlabelled_id')return R(url,'text/html','<div data-id="right42">Unlabelled response</div>');
      if(scenario!=='html'){
        const data={
          mixed:{results:[
            {title:'Unrelated Movie',year:2020,source:'https://cdn.example/wrong.m3u8'},
            {title:'Fixture Movie',year:2018,source:'https://cdn.example/remake.m3u8'},
            {title:'Fixture Movie',year:2020,source:'https://cdn.example/correct.m3u8'}
          ]},
          unrelated:{results:[{title:'Unrelated Movie',year:2020,source:'https://cdn.example/wrong.m3u8'}]},
          unlabelled:{source:'https://cdn.example/unlabelled.m3u8'},
          unrelated_id:{results:[{title:'Unrelated Movie',year:2020,id:'bad42'}]},
          wrong_year_id:{results:[{title:'Fixture Movie',year:2018,id:'remake42'}]},
          matching_id:{results:[{title:'Fixture Movie',year:2020,id:'right42'}]},
          sequel_id:{results:[{title:'Fixture Movie 2',year:2020,id:'sequel42'}]},
          sequel_source:{results:[{title:'Fixture Movie Returns',year:2020,source:'https://cdn.example/wrong.m3u8'}]},
          quality_label:{results:[{title:'Fixture Movie VF 1080p',year:2020,source:'https://cdn.example/correct.m3u8'}]},
          year_label:{results:[{title:'Fixture Movie (2020)',year:2020,source:'https://cdn.example/correct.m3u8'}]},
          related_source:{title:'Fixture Movie',year:2020,source:'https://cdn.example/correct.m3u8',
            related:[{title:'Fixture Movie 2',year:2020,source:'https://cdn.example/wrong.m3u8'}]},
          nested_work_sources:{title:'Fixture Movie',year:2020,streams:[
            {title:'Unrelated Movie',year:2018,source:'https://cdn.example/wrong.m3u8'},
            {title:'Server 1',source:'https://cdn.example/correct.m3u8'}]},
          recommendation_only:{title:'Fixture Movie',year:2020,related:[
            {title:'Unrelated Movie',year:2020,id:'bad42',source:'https://cdn.example/wrong.m3u8'}]},
          related_id:{title:'Fixture Movie',year:2020,id:'right42',
            recommendations:[{title:'Unrelated Movie',year:2020,id:'bad42'}]},
          nested_work_id:{title:'Fixture Movie',year:2020,streams:[
            {title:'Unrelated Movie',year:2020,id:'bad42'},
            {title:'Fixture Movie',year:2020,id:'right42'}]},
          nested_sequel_source:{title:'Fixture Movie',year:2020,streams:[
            {title:'Fixture Movie 2',id:'sequel42',source:'https://cdn.example/wrong.m3u8'}]},
          nested_sequel_id:{title:'Fixture Movie',year:2020,streams:[
            {title:'Fixture Movie Returns',id:'sequel42'},
            {title:'Fixture Movie',id:'right42'}]},
          nested_quality_label:{title:'Fixture Movie',year:2020,streams:[
            {title:'Fixture Movie VF 1080p',source:'https://cdn.example/correct.m3u8'}]}
        };
        if(!Object.prototype.hasOwnProperty.call(data,scenario))throw new Error('unknown scenario '+scenario);
        return R(url,'application/json',JSON.stringify(data[scenario]));
      }
      return R(url,'text/html; charset=utf-8','<a href="/player/42">Fixture Movie 2020</a>');
    }
    if(url.startsWith('https://demo.example/api/source/')){
      if(url!=='https://demo.example/api/source/right42')throw new Error('wrong work ID requested: '+url);
      return R(url,'application/json',JSON.stringify({title:'Fixture Movie',year:2020,source:'https://cdn.example/bound.m3u8'}));
    }
    if(url==='https://demo.example/player/42'){
      return R(url,'text/html; charset=utf-8','<script>var player={file:"https://cdn.example/master.m3u8"};</script>');
    }
    // Only the expected media work and direct-source controls are served.
    // Unknown/wrong-title/wrong-year CDN URLs must remain hard failures.
    if(['master','correct','unlabelled','bound'].some(name=>url==='https://cdn.example/'+name+'.m3u8')){
      return R(url,'application/vnd.apple.mpegurl','#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\nseg.ts\n#EXT-X-ENDLIST\n');
    }
    throw new Error('unexpected '+method+' '+url);
  }
};
sandbox.globalThis=sandbox;
vm.runInNewContext(src,sandbox,{timeout:5000});
sandbox.module.exports.getStreams({
  tmdbId:'1',mediaType:'movie',title:'Fixture Movie',year:2020
}).then(rows=>console.log(JSON.stringify({rows,calls}))).catch(err=>{console.error(err);process.exit(1)});
"""

with tempfile.TemporaryDirectory() as directory:
    runner_path = Path(directory) / "request-recipe.cjs"
    runner_path.write_text(runner, encoding="utf-8")
    result = subprocess.run(
        ["node", str(runner_path), _node_source_path(directory, source)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=25,
    )
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout.strip())
    # Execute the generated recovery runtime on *structured recipe responses*.
    # This route bypassed the identity gate of runtime_response_salvage_v1.
    variant_results = {}
    for scenario in ("mixed", "unrelated", "unlabelled", "sequel_source", "quality_label", "year_label", "related_source", "nested_work_sources", "recommendation_only", "nested_sequel_source", "nested_quality_label"):
        execution = subprocess.run(
            ["node", str(runner_path), _node_source_path(directory, source), scenario],
            cwd=ROOT, capture_output=True, text=True, timeout=25,
        )
        assert execution.returncode == 0, (scenario, execution.stderr)
        variant_results[scenario] = json.loads(execution.stdout.strip())
    # Two-step search -> ID-bound source request must never consume the ID
    # of a labelled unrelated work or a same-title, wrong-year remake.
    binding_results = {}
    for scenario in ("unrelated_id", "wrong_year_id", "matching_id", "sequel_id", "html_wrong_id", "html_mixed_id", "html_unlabelled_id", "related_id", "nested_work_id", "recommendation_only", "nested_sequel_source", "nested_sequel_id"):
        execution = subprocess.run(
            ["node", str(runner_path), _node_source_path(directory, binding_source), scenario],
            cwd=ROOT, capture_output=True, text=True, timeout=25,
        )
        assert execution.returncode == 0, (scenario, execution.stderr)
        binding_results[scenario] = json.loads(execution.stdout.strip())

for scenario in ("unrelated_id", "wrong_year_id", "sequel_id", "html_wrong_id", "recommendation_only", "nested_sequel_source"):
    result = binding_results[scenario]
    assert result["rows"] == [], (scenario, result)
    assert not any("/api/source/" in item["url"] for item in result["calls"]), (scenario, result)
assert [row["url"] for row in binding_results["matching_id"]["rows"]] == [
    "https://cdn.example/bound.m3u8"
], binding_results["matching_id"]
assert any(
    row["url"] == "https://demo.example/api/source/right42"
    for row in binding_results["matching_id"]["calls"]
), binding_results["matching_id"]
for scenario in ("html_mixed_id", "html_unlabelled_id", "related_id", "nested_work_id", "nested_sequel_id"):
    result = binding_results[scenario]
    assert [row["url"] for row in result["rows"]] == [
        "https://cdn.example/bound.m3u8"
    ], (scenario, result)
    assert any(row["url"] == "https://demo.example/api/source/right42"
               for row in result["calls"]), (scenario, result)
    assert not any("/api/source/sequel42" in row["url"]
                   for row in result["calls"]), (scenario, result)

assert [row["url"] for row in variant_results["mixed"]["rows"]] == [
    "https://cdn.example/correct.m3u8"
], variant_results["mixed"]
assert not any(
    "wrong.m3u8" in row["url"] or "remake.m3u8" in row["url"]
    for row in variant_results["mixed"]["calls"]
), variant_results["mixed"]
assert variant_results["unrelated"]["rows"] == [], variant_results["unrelated"]
assert variant_results["recommendation_only"]["rows"] == [], variant_results["recommendation_only"]
assert variant_results["nested_sequel_source"]["rows"] == [], variant_results["nested_sequel_source"]
assert [row["url"] for row in variant_results["nested_quality_label"]["rows"]] == [
    "https://cdn.example/correct.m3u8"
], variant_results["nested_quality_label"]
for scenario in ("related_source", "nested_work_sources"):
    rows = variant_results[scenario]["rows"]
    assert [row["url"] for row in rows] == ["https://cdn.example/correct.m3u8"], (scenario, rows)
    assert not any("wrong.m3u8" in row["url"] or "Server%201" in row["url"]
                   for row in variant_results[scenario]["calls"]), variant_results[scenario]
assert variant_results["sequel_source"]["rows"] == [], variant_results["sequel_source"]
assert not any("wrong.m3u8" in row["url"] for row in variant_results["sequel_source"]["calls"]), variant_results["sequel_source"]
for label in ("quality_label", "year_label"):
    assert [row["url"] for row in variant_results[label]["rows"]] == [
        "https://cdn.example/correct.m3u8"
    ], (label, variant_results[label])
assert [row["url"] for row in variant_results["unlabelled"]["rows"]] == [
    "https://cdn.example/unlabelled.m3u8"
], variant_results["unlabelled"]

assert len(data["rows"]) == 1, data
assert data["rows"][0]["url"] == "https://cdn.example/master.m3u8", data
assert data["rows"][0]["isDirect"] is True, data

search_calls = [row for row in data["calls"] if row["url"] == "https://demo.example/engine/ajax/search.php"]
assert len(search_calls) == 1, data
assert search_calls[0]["method"] == "POST", data
assert search_calls[0]["body"] == "query=Fixture%20Movie&page=1", data
assert search_calls[0]["headers"]["Content-Type"] == "application/x-www-form-urlencoded", data
assert search_calls[0]["headers"]["User-Agent"] == "NiakVIO-Recipe-Test/1.0", data
assert any(row["url"] == "https://demo.example/player/42" for row in data["calls"]), data
assert any(row["url"] == "https://cdn.example/master.m3u8" for row in data["calls"]), data

print("adaptive request recipe behavior test passed")
