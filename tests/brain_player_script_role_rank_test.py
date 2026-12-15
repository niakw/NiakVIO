#!/usr/bin/env python3
"""Exercise real generated Brain JS: a late source-owned reader beats four inert scripts.

This proves bounded request selection/execution, NOT provider playback.
No downloaded remote JavaScript is executed; only owned static requests are parsed.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "brain_player_script_rank", ROOT / "scripts/adaptive_runtime/runtime_recovery_generator.py"
)
assert spec and spec.loader
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

parent = (
    'module.exports={getStreams:async function(){return ['
    '{name:"Synthetic",url:"https://player.example/watch/fixture",isDirect:false}'
    ']}};'
)
options = {
    "provider_name": "Synthetic",
    "base_url": "https://provider.example",
    "types": ["movie"],
    "search_paths": [],
    "direct_paths": [],
    "request_recipes": [],
    "document_request_mining": True,
    "scripted_request_mining": True,
    "max_pages": 8,
    "max_embeds": 6,
    "max_depth": 4,
    "timeout_ms": 2500,
}
runner = r"""
const vm = require('vm'), fs = require('fs');
const source = fs.readFileSync(process.argv[2], 'utf8');
const mode = process.argv[3] || 'ranked', calls = [], causal = {};
const untrusted = {
 'https://player.example/assets/player-resolver.js':
 'const e={get:function(){}};e.get("/api/terminal-player")',
};
function response(url,type,body,status=200){
 return {
  ok: status>=200&&status<300, status, url,
  headers:{get:(k)=>String(k).toLowerCase()==='content-type'?type:null,getSetCookie:()=>[]},
  text:async()=>String(body),json:async()=>JSON.parse(String(body)),
  clone(){return response(url,type,body,status)}
 };
}
function html(){
 let scripts = [];
 if(mode==='ranked'){
  scripts = [
   '/assets/analytics-0.js','/assets/vendor-1.js',
   '/assets/analytics-2.js','/assets/vendor-3.js',
   '/assets/player-resolver.js',
   'https://evil.example/reader.js',
  ];
 }else if(mode==='fallback'){
  scripts = ['/assets/analytics-0.js','/assets/vendor-1.js'];
 }else if(mode==='bounded'){
  scripts = Array.from({length:96},(_,i)=>'/assets/vendor-'+i+'.js');
  scripts.push('/assets/player-resolver.js');
 }else throw Error('unrecognized scenario');
 return '<html>'+scripts.map(u=>'<script src="'+u+'"></script>').join('')+'</html>';
}
const sandbox={
 module:{exports:{}},exports:{}, URL, URLSearchParams, AbortController,
 setTimeout,clearTimeout,
 __nuvioBrainCausalEvent:(name)=>{causal[name]=(causal[name]||0)+1;return true},
 fetch:async(input,init={})=>{
  const url=String(input), method=String(init.method||'GET').toUpperCase();
  calls.push({url,method,redirect:init.redirect||'follow'});
  if(url.includes('api.themoviedb.org')) return response(url,'application/json',
    '{"title":"Synthetic Movie","original_title":"Synthetic Movie","release_date":"2020-02-02"}');
  if(url==='https://player.example/watch/fixture') return response(url,'text/html',html());
  if(url in untrusted) return response(url,'application/javascript',untrusted[url]);
  if(url==='https://player.example/api/terminal-player') return response(url,'application/json',
    '{"source":"https://cdn.example/hls/master.m3u8"}');
  if(url.startsWith('https://player.example/assets/')) return response(url,'application/javascript',
    'const analyticsSeen=true;');
  if(url==='https://cdn.example/hls/master.m3u8') return response(url,
    'application/vnd.apple.mpegurl','#EXTM3U\n#EXTINF:8,\nsegment.ts\n');
  const parsed=new URL(url,'https://player.example');
  if(parsed.hostname==='evil.example'||parsed.hostname.endsWith('.evil.example'))throw Error('cross-origin escaped');
  return response(url,'text/plain','not found',404);
 }
};
sandbox.globalThis=sandbox;
vm.runInNewContext(source,sandbox,{timeout:6000});
sandbox.module.exports.getStreams({tmdbId:'11',mediaType:'movie',title:'Synthetic Movie',year:2020})
 .then(rows=>process.stdout.write(JSON.stringify({calls,causal,returned:rows.length})))
 .catch(e=>{console.error(e.stack||e);process.exit(1)});
"""
def foreign_host_url(raw: str) -> bool:
    try:
        host = (urlsplit(raw).hostname or "").lower()
        return host == "evil.example" or host.endswith(".evil.example")
    except ValueError:
        return True


def is_player_asset_url(raw: str) -> bool:
    try:
        parsed = urlsplit(raw)
        return (parsed.scheme == "https" and parsed.hostname == "player.example"
                and parsed.path.startswith("/assets/"))
    except ValueError:
        return False


with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    (root / "runner.cjs").write_text(runner, encoding="utf-8")
    for profile in (
        "external_player_script_request_bootstrap_v1",
        "player_response_continuation_v1",
    ):
        generated = gen.apply(parent, {**options, "new_strategy_id": profile})
        assert "https://evil.example/reader.js" not in generated
        assert "function externalScriptUrls(" in generated
        (root / "generated.cjs").write_text(generated, encoding="utf-8")
        for mode in ("ranked", "fallback", "bounded"):
            run = subprocess.run(
                ["node", str(root / "runner.cjs"), str(root / "generated.cjs"), mode],
                cwd=ROOT, capture_output=True, text=True, timeout=35,
            )
            assert run.returncode == 0, (profile, mode, run.stdout, run.stderr)
            obj = json.loads(run.stdout)
            urls = [row["url"] for row in obj["calls"]]
            assert not any(foreign_host_url(url) for url in urls), (profile, mode, obj)
            reader = "https://player.example/assets/player-resolver.js"
            terminal = "https://player.example/api/terminal-player"
            if mode == "ranked":
                assert urls.count(reader) == 1, (profile, mode, obj)
                assert urls.count(terminal) == 1, (profile, mode, obj)
                assert len([url for url in urls if is_player_asset_url(url)]) <= 4, (profile, mode, obj)
                assert obj["calls"][urls.index(terminal)]["redirect"] == "manual", obj
            elif mode == "fallback":
                for expected in ("analytics-0.js", "vendor-1.js"):
                    assert any(url.endswith(expected) for url in urls), (profile, mode, obj)
                assert terminal not in urls, (profile, mode, obj)
            else:
                assert reader not in urls and terminal not in urls, (profile, mode, obj)

print(
    "FIELD_TEST_BRAIN_SCRIPT_RANK profiles=2 "
    "late_owned_player_request=2 late_terminal_probe=2 "
    "script_cap=4 tag_scan_cap=96 "
    "fallback_preserved=true cross_origin_blocked=true "
    "remote_javascript_executed=false native_playback=false publication=false"
)
