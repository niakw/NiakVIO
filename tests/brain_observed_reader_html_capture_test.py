#!/usr/bin/env python3
"""Causal diff: real native getStreams HTTP HTML must reach Brain static miner.

The fixture uses an intentionally opaque route without "watch"/"player" in
its URL, so lexical URL capture and search fallback cannot find the HTML.
Only the new bounded response-clone bridge can inspect its owned <script>.
Never executes downloaded JS or promotes returned URLs to native playback.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "native_reader_html_capture", ROOT / "scripts/adaptive_runtime/runtime_recovery_generator.py",
)
assert spec and spec.loader
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)
parent = ('module.exports={getStreams:async function(){'
          'await globalThis.fetch("https://provider.example/r/7ffb");return []}};')
options = {
    "provider_name": "Synthetic",
    "base_url": "https://provider.example",
    "endpoint_origins": ["https://provider.example"],
    "types": ["movie"],
    "search_paths": [],
    "direct_paths": [],
    "request_recipes": [],
    "document_request_mining": True,
    "scripted_request_mining": True,
    "max_pages": 8, "max_embeds": 6, "max_depth": 4,
    "timeout_ms": 2000,
}
runner = r"""
const fs=require('fs'),vm=require('vm');
const source=fs.readFileSync(process.argv[2],'utf8'),mode=process.argv[3]||'owned';
const calls=[],causal={};
function response(url,type,body,status=200){
 const headers={get:k=>k.toLowerCase()==='content-type'?type:null,getSetCookie:()=>[]};
 const raw=new TextEncoder().encode(String(body));
 const stream=(mode.startsWith('streaming-')&&url==='https://provider.example/r/7ffb')?
  {getReader(){let offset=0;return {
   async read(){if(offset>=raw.length)return {done:true,value:undefined};const value=raw.subarray(offset,Math.min(raw.length,offset+4096));offset+=value.byteLength;return {done:false,value}},
   cancel(){return Promise.resolve()},releaseLock(){}
  }}}:undefined;
 return {ok:status>=200&&status<300,status,url,headers,body:stream,
  text:async()=>String(body),json:async()=>JSON.parse(String(body)),
  clone(){return response(url,type,body,status)}};
}
const sandbox={module:{exports:{}},exports:{},URL,URLSearchParams,AbortController,TextDecoder,
 setTimeout,clearTimeout,fetch:async(input,init={})=>{
  const url=String(input),method=String(init.method||'GET'),body=String(init.body||'');
  calls.push({url,method,body,redirect:init.redirect});
  if(url.includes('api.themoviedb.org'))return response(url,'application/json',
    '{"title":"Synthetic Movie","original_title":"Synthetic Movie","release_date":"2020-01-01"}');
  if(/^https:\/\/provider\.example\/noise-[123]$/.test(url))return response(url,'text/html',
   '<html><script src="/assets/vendor-'+url.slice(-1)+'.js"></script></html>');
  if(/^https:\/\/provider\.example\/assets\/vendor-[123]\.js$/.test(url))return response(url,'application/javascript',
   'const unrelatedLibrary=true;');
  if(url==='https://provider.example/r/7ffb'){
   if(mode.startsWith('inline-')){
    const embed=mode==='inline-private'?'http://127.0.0.1/embed/fixture':'/embed/fixture';
    const html=mode==='inline-decoy'?
      '<html><script>const decoy="<iframe src=/embed/fixture>";</script></html>':
      '<html><script>window.reader={};</script><iframe src="'+embed+'"></iframe></html>';
    return response(url,'text/html',html);
   }
   const tag='<html><script src="'+(mode==='foreign'?'https://evil.example/tracker.js':'/assets/source-reader.js')+'"></script></html>';
   const html=(mode==='oversize'||mode==='streaming-oversize')?tag+'Z'.repeat(160000):
      (mode==='late-script'||mode==='streaming-late-script')?'Z'.repeat(140000)+tag:
      mode==='streaming-medium-script'?'Z'.repeat(90000)+tag:
      mode==='streaming-too-large-late'?'Z'.repeat(650000)+tag:tag;
   return response(url,'text/html',html);
  }
  if(url==='https://provider.example/embed/fixture')
   return mode==='inline-html-only'
    ?response(url,'text/html','<html>no media</html>')
    :response(url,'application/vnd.apple.mpegurl','#EXTM3U\n#EXTINF:6,\npart.ts\n');
  if(url==='https://player.example/embed/opaque'||url==='https://player.example/page/opaque')
   return response(url,'text/html','<html><script src="'+(mode==='foreign-script'?'https://other.example/track.js':'/assets/source-reader.js')+'"></script></html>');
  if(url==='https://player.example/assets/source-reader.js')return response(url,'application/javascript',
   'const path="/api/source";fetch(path,{method:"POST",body:JSON.stringify({media:"fixture-video"})});');
  if(url==='https://player.example/api/source'){
   if(method!=='POST'||body!=='{"media":"fixture-video"}')return response(url,'application/json','{"error":"wrong-method"}',405);
   return response(url,'application/json','{"source":"https://media.example/token/opaque"}');
  }
  if(url==='https://provider.example/assets/source-reader.js')return response(url,'application/javascript',
   'const path="/api/source";fetch(path,{method:"POST",body:JSON.stringify({media:"fixture-video"})});fetch("/login");fetch("https://evil.example/private");');
  if(url==='https://provider.example/api/source'){
   if(method!=='POST'||body!=='{"media":"fixture-video"}')return response(url,'application/json','{"error":"wrong-method"}',405);
   return response(url,'application/json','{"source":"https://media.example/token/opaque"}');
  }
  if(url==='https://media.example/token/opaque')return response(url,'application/vnd.apple.mpegurl',
   '#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\npart.ts\n#EXT-X-ENDLIST\n');
  if(url.startsWith('https://evil.example')||url.includes('/login'))throw Error('forbidden');
  return response(url,'text/plain','missing',404);
 }};
sandbox.__probeMode=mode;
sandbox.globalThis=sandbox;
sandbox.__nuvioBrainCausalEvent=n=>{causal[n]=(causal[n]||0)+1};
vm.runInNewContext(source,sandbox,{timeout:5000});
sandbox.module.exports.getStreams({tmdbId:'101',mediaType:'movie',title:'Synthetic Movie',year:2020})
 .then(rows=>process.stdout.write(JSON.stringify({rows,calls,causal})))
 .catch(err=>{console.error(err.stack||err);process.exit(1)});
"""
with tempfile.TemporaryDirectory() as td:
    folder = Path(td)
    runner_path = folder / "runner.cjs"
    runner_path.write_text(runner, encoding="utf-8")
    outputs = {}
    for profile in ("document_request_contract_mining_v2",
                    "external_player_script_request_bootstrap_v1"):
        source = generator.apply(parent, {**options, "new_strategy_id": profile})
        assert "fixture-video" not in source
        module = folder / (profile + ".cjs")
        module.write_text(source, encoding="utf-8")
        for mode in ("owned", "foreign", "oversize", "streaming-oversize", "late-script",
                     "streaming-late-script", "streaming-medium-script",
                     "streaming-too-large-late", "inline-embed", "inline-private",
                     "inline-decoy", "inline-html-only"):
            result = subprocess.run(
                ["node", str(runner_path), str(module), mode],
                cwd=ROOT, capture_output=True, text=True, timeout=30,
            )
            assert result.returncode == 0, (profile, mode, result.stderr[:400])
            outputs[profile, mode] = json.loads(result.stdout)
    old_inline = outputs["document_request_contract_mining_v2", "inline-embed"]
    new_inline = outputs["external_player_script_request_bootstrap_v1", "inline-embed"]
    assert not old_inline["rows"], old_inline
    assert len(new_inline["rows"]) == 1 and new_inline["rows"][0]["isDirect"], new_inline
    assert new_inline["rows"][0]["url"] == "https://provider.example/embed/fixture", new_inline
    assert new_inline["causal"].get("observed_reader_embedded_candidate", 0) >= 1, new_inline
    assert new_inline["causal"].get("observed_reader_embedded_terminal", 0) >= 1, new_inline
    for negative in ("inline-private", "inline-decoy", "inline-html-only"):
        evidence = outputs["external_player_script_request_bootstrap_v1", negative]
        assert not any(row.get("isDirect") for row in evidence["rows"]), (negative, evidence)
        assert not any("127.0.0.1" in call["url"] for call in evidence["calls"]), (negative, evidence)
    old = outputs["document_request_contract_mining_v2", "owned"]
    new = outputs["external_player_script_request_bootstrap_v1", "owned"]
    blocked = outputs["external_player_script_request_bootstrap_v1", "foreign"]
    oversized = outputs["external_player_script_request_bootstrap_v1", "oversize"]
    streaming = outputs["external_player_script_request_bootstrap_v1", "streaming-oversize"]
    late = outputs["external_player_script_request_bootstrap_v1", "late-script"]
    late_stream = outputs["external_player_script_request_bootstrap_v1", "streaming-late-script"]
    medium_stream = outputs["external_player_script_request_bootstrap_v1", "streaming-medium-script"]
    too_large = outputs["external_player_script_request_bootstrap_v1", "streaming-too-large-late"]
    terminal = "https://media.example/token/opaque"
    assert not any(row.get("url") == terminal for row in old["rows"]), old
    assert len([row for row in new["rows"]
                if row.get("url") == terminal and row.get("isDirect")]) == 1, new
    assert not any(row.get("url") == terminal for row in blocked["rows"]), blocked
    assert any(row.get("url") == terminal and row.get("isDirect") for row in oversized["rows"]), oversized
    assert any(row.get("url") == terminal and row.get("isDirect") for row in streaming["rows"]), streaming
    assert any(row.get("url") == terminal and row.get("isDirect") for row in late["rows"]), late
    assert any(row.get("url") == terminal and row.get("isDirect") for row in late_stream["rows"]), late_stream
    assert any(row.get("url") == terminal and row.get("isDirect") for row in medium_stream["rows"]), medium_stream
    assert not any(row.get("url") == terminal for row in too_large["rows"]), too_large
    assert late_stream["causal"].get("external_script_fetch_attempted",0)>=1,late_stream
    assert oversized["causal"].get("observed_reader_html_selected", 0) >= 1, oversized
    assert len([call for call in new["calls"]
                if call["url"] == "https://provider.example/assets/source-reader.js"]) == 1, new
    posts = [call for call in new["calls"]
             if call["url"] == "https://provider.example/api/source"]
    assert len(posts) == 1 and posts[0]["method"] == "POST", new
    assert posts[0]["body"] == '{"media":"fixture-video"}', posts
    assert new["causal"].get("external_script_fetch_attempted", 0) >= 1, new
    assert new["causal"].get("observed_reader_html_selected", 0) >= 1, new
    assert new["causal"].get("observed_reader_script_candidates", 0) >= 1, new
    assert new["causal"].get("observed_reader_script_empty", 0) == 0, new
    assert new["causal"].get("observed_reader_bootstrap_docs", 0) >= 1, new
    assert new["causal"].get("external_script_request_executed", 0) >= 1, new
    assert not any("evil.example" in call["url"] or "/login" in call["url"]
                   for value in outputs.values() for call in value["calls"]), outputs
    # Three unrelated, 2xx HTML/script responses precede the opaque reader.
    # A FIFO limit of 3 hides the only real script, while a bounded
    # source-owned role ranking must retain it without touching foreign URLs.
    crowded_parent = (
        'module.exports={getStreams:async function(){'
        'await globalThis.fetch("https://provider.example/noise-1");'
        'await globalThis.fetch("https://provider.example/noise-2");'
        'await globalThis.fetch("https://provider.example/noise-3");'
        'await globalThis.fetch("https://provider.example/r/7ffb");'
        'return []}};'
    )
    crowded = {}
    for profile in ("document_request_contract_mining_v2",
                    "external_player_script_request_bootstrap_v1"):
        crowded_js = generator.apply(crowded_parent, {**options, "new_strategy_id": profile})
        assert "fixture-video" not in crowded_js
        file_path = folder / ("crowded-" + profile + ".cjs")
        file_path.write_text(crowded_js, encoding="utf-8")
        run = subprocess.run(
            ["node", str(runner_path), str(file_path), "owned"],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        assert run.returncode == 0, (profile, run.stderr[:400])
        crowded[profile] = json.loads(run.stdout)
    assert not any(row.get("url") == terminal
                   for row in crowded["document_request_contract_mining_v2"]["rows"])
    assert any(row.get("url") == terminal and row.get("isDirect")
               for row in crowded["external_player_script_request_bootstrap_v1"]["rows"]), crowded
    # External player HTML is a *temporary navigation scope*, never a new
    # provider-owned origin. Require the exact provider-owned Referer and
    # player path before any same-origin static script fetch.
    foreign_parent = (
        'module.exports={getStreams:async function(){'
        'const mode=globalThis.__probeMode;'
        'const page=mode==="foreign-generic"?"https://player.example/page/opaque":'
        '"https://player.example/embed/opaque";'
        'await globalThis.fetch(page,{headers:{Referer:'
        'mode==="foreign-untrusted-ref"?"https://other.example/":"https://provider.example/"}});'
        'return []}};'
    )
    foreign_results={}
    for profile in ("document_request_contract_mining_v2",
                    "external_player_script_request_bootstrap_v1"):
        foreign_js=generator.apply(foreign_parent,{**options,"new_strategy_id":profile})
        assert "fixture-video" not in foreign_js
        file_path=folder/("foreign-player-"+profile+".cjs")
        file_path.write_text(foreign_js,encoding="utf-8")
        for mode in ("foreign-trusted","foreign-untrusted-ref","foreign-generic","foreign-script"):
            run=subprocess.run(["node",str(runner_path),str(file_path),mode],
                               cwd=ROOT,capture_output=True,text=True,timeout=30)
            assert run.returncode==0,(profile,mode,run.stderr[:400])
            foreign_results[profile,mode]=json.loads(run.stdout)
    assert not any(row.get("url")==terminal for row in foreign_results["document_request_contract_mining_v2","foreign-trusted"]["rows"])
    trusted=foreign_results["external_player_script_request_bootstrap_v1","foreign-trusted"]
    assert any(row.get("url")==terminal and row.get("isDirect") for row in trusted["rows"]),trusted
    assert trusted["causal"].get("observed_reader_html_selected",0)>=1,trusted
    for mode in ("foreign-untrusted-ref","foreign-generic","foreign-script"):
        blocked=foreign_results["external_player_script_request_bootstrap_v1",mode]
        assert not any(row.get("url")==terminal for row in blocked["rows"]),(mode,blocked)
        assert not any("player.example/assets/source-reader.js" in row["url"] for row in blocked["calls"]),(mode,blocked)
    assert not any("other.example" in row["url"] for result in foreign_results.values() for row in result["calls"])
    print(
        "FIELD_BRAIN_NATIVE_READER_HTML_BRIDGE "
        "old_media=0 new_media=1 unlabelled_player_route=true "
        "owned_html_response_cloned=true same_origin_static_post=true "
        "cross_origin_blocked=true js_not_executed=true "
        "native_playback=false publication=false head_tail_independent=true "
        "stream_late_script=true stream_contiguous_short=true over_budget_blocked=true"
    )
