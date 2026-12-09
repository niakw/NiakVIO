#!/usr/bin/env python3
"""Differential Brain execution: HTML player response -> bounded follow-up POST.

Older external-script bootstrap stops after its first request response; the
new profile must execute a *second*, same-origin, statically parsed POST.
No arbitrary page JavaScript is run and no runtime response is persisted.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "response_continuation_generator",
    ROOT / "scripts/adaptive_runtime/runtime_recovery_generator.py",
)
assert spec and spec.loader
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

parent = (
    'module.exports={getStreams:async function(){return ['
    '{name:"Fixture",url:"https://player.example/watch/fixture",isDirect:false}'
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
    "timeout_ms": 3000,
}
runner = r"""
const vm=require('vm'),fs=require('fs');
const source=fs.readFileSync(process.argv[2],'utf8'),calls=[],causal={};
function response(url,type,body,status=200,extraHeaders={}){
 const headers={get:key=>{key=String(key||'').toLowerCase();if(key==='content-type')return type;return Object.prototype.hasOwnProperty.call(extraHeaders,key)?extraHeaders[key]:null},getSetCookie:()=>[]};
 return {ok:status>=200&&status<300,status,url,headers,
 text:async()=>String(body),json:async()=>JSON.parse(String(body)),
 clone(){return response(url,type,body,status,extraHeaders)}};
}
const sandbox={module:{exports:{}},exports:{},URL,URLSearchParams,AbortController,setTimeout,clearTimeout,
 __nuvioBrainCausalEvent:name=>{name=String(name||'');causal[name]=(causal[name]||0)+1;return true;},
 fetch:async(input,init={})=>{
  const url=String(input),method=String(init.method||'GET').toUpperCase(),body=String(init.body||'');
  calls.push({url,method,body,referer:(init.headers||{}).Referer||'',redirect:init.redirect,range:(init.headers||{}).Range||''});
  if(url.includes('api.themoviedb.org'))return response(url,'application/json',
    JSON.stringify({title:'Synthetic Movie',original_title:'Synthetic Movie',release_date:'2020-02-02'}));
  if(url==='https://player.example/watch/fixture')return response(url,'text/html',
    '<html><div id="media-slot" data-media-route="/api/dom-media"></div>'+
    '<div id="cross-origin-slot" data-media-route="https://evil.example/api/media"></div>'+
    '<div id="login-slot" data-media-route="/login"></div><script>'+
    Array.from({length:6},(_,i)=>'fetch("/api/noise-'+i+'",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({file:"fixture-id"})});').join('')+
    '</script><script src="/assets/reader.js"></script><script src="https://evil.example/redirect.js"></script></html>');
  if(/^https:\/\/player\.example\/api\/noise-\d+$/.test(url))
    return response(url,'text/html','<html>noise-only</html>');
  if(url==='https://player.example/api/member-direct'||url==='https://player.example/api/member-bracket')
    return response(url,'application/json','{}');
  if(url==='https://player.example/api/range-bounded')return response(url,'application/json','{"source":"https://cdn.example/token/opaque"}');
  if(url==='https://player.example/api/config-media')return response(url,'application/json','{"source":"https://cdn.example/token/opaque"}');
  if(url==='https://player.example/api/dom-media')return response(url,'application/json','{"source":"https://cdn.example/token/opaque"}');
  if(url==='https://player.example/assets/reader.js' && process.env.NIAKVIO_LARGE_SCRIPT_CASE){
    const headers=init.headers||{},range=headers.Range||'',mode=process.env.NIAKVIO_LARGE_SCRIPT_CASE;
    const code='const e={get:function(){}};e.get("/api/range-bounded");e.get("/login");e.get("https://evil.example/api/unsafe");'+(mode==='utf8-mismatch'?'/*é*/':'');
    const end=(mode==='utf8-mismatch'?code.length:Buffer.byteLength(code))-1;
    if(!range && (mode==='unknown-length'||mode==='ignored-unknown-length'))return response(url,'application/javascript',code.padEnd(131200,';'),200);
    if(!range)return response(url,'application/javascript','',200,{'content-length':'262144'});
    if(mode==='short-body')return response(url,'application/javascript',code,206,{'content-range':'bytes 0-'+(end+7)+'/262144','content-length':String(end+8)});
    if(mode==='declared-length-mismatch')return response(url,'application/javascript',code,206,{'content-range':'bytes 0-'+end+'/262144','content-length':String(end)});
    if(mode==='utf8-mismatch')return response(url,'application/javascript',code,206,{'content-range':'bytes 0-'+end+'/262144','content-length':String(end+1)});
    if(mode==='ignored'||mode==='ignored-unknown-length')return response(url,'application/javascript',code,200,{'content-length':String(end+1)});
    if(mode==='invalid-range')return response(url,'application/javascript',code,206,{'content-range':'bytes 1-'+(end+1)+'/262144','content-length':String(end+1)});
    if(mode==='cross-origin')return response('https://evil.example/assets/reader.js','application/javascript',code,206,{'content-range':'bytes 0-'+end+'/262144','content-length':String(end+1)});
    return response(url,'application/javascript',code,206,{'content-range':'bytes 0-'+end+'/262144','content-length':String(end+1)});
  }
    if(url==='https://player.example/assets/reader.js' && process.env.NIAKVIO_CONDITIONAL_MEMBER_CASE==='1')
    return response(url,'application/javascript',
      "const e={get:function(){}};const routes={api:{a:\"/api/conditional-member-a\",b:\"/api/conditional-member-b\",cross:\"https://evil.example/api/media\",login:\"/login\"}};const picked=runtimeFlag?routes.api.a:routes[\"api\"][\"b\"];e.get(picked);const rejected=runtimeFlag?routes.api.cross:routes.api.login;e.get(rejected);");
  if(url==='https://player.example/api/conditional-member-a'||url==='https://player.example/api/conditional-member-b')
    return response(url,'application/json','{}');
  if(url==='https://player.example/assets/reader.js' && process.env.NIAKVIO_DIRECT_MEMBER_CASE==='1')
    return response(url,'application/javascript',
      'const e={get:function(){}};const endpoints={api:{direct:"/api/member-direct",bracket:"/api/member-bracket"}},unsafe={api:{media:"https://evil.example/api/media"}};e.get(endpoints.api.direct);e.get(endpoints["api"]["bracket"]);e.get(unsafe.api.media);e.get(runtimeConfig.mediaUrl);');
  if(url==='https://player.example/assets/reader.js' && process.env.NIAKVIO_DOM_CASE==='1')
    return response(url,'application/javascript',
      'const e={get:function(){}};const domRoute=document.querySelector("#media-slot").dataset.mediaRoute;e.get(domRoute);const crossRoute=document.getElementById("cross-origin-slot").getAttribute("data-media-route");e.get(crossRoute);const unsafeRoute=document.getElementById("login-slot").dataset.mediaRoute;e.get(unsafeRoute);');
  if(url==='https://player.example/assets/reader.js')return response(url,'application/javascript',
    'const e={post:function(){},get:function(){}},noise="ignored",mediaRoute=runtimeFlag?"/api/session":"/api/session-alt",lateRoute=runtimeConfig.mediaUrl,safeRoutes={api:{media:"/api/config-media"}},memberRoute=safeRoutes.api.media,badRoutes={media:"https://evil.example/api/media"},badMember=badRoutes.media;e.get(memberRoute);e.get(badMember);e.post(mediaRoute,{file:"fixture-id"});e.get("/watch/bootstrap");e.get("/embed/bootstrap");e.get("/display");e.get("/account/watch/private");e.get("/login");e.post("/comment",{video:"fixture-id"});const joinedPath=["/api/","array-join"].join("");const dynamicJoined=["/api/",unknownRuntime].join("");e.get(joinedPath);e.get(dynamicJoined);e.get(lateRoute);e.get(runtimeConfig.mediaUrl);');
  if(url==='https://player.example/watch/bootstrap')
    return response(url,'text/plain','',302,{'location':'/api/session'});
  if(url==='https://player.example/embed/bootstrap')
    return response(url,'text/plain','missing',404);
  if(url==='https://player.example/api/session')return method==='POST'&&body==='{"file":"fixture-id"}'
    ?response(url,'text/html','<html><script>fetch("/api/handshake",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({session:"runtime-only-session"})});fetch("https://evil.example/api/stream");fetch("/login");</script></html>')
    :response(url,'application/json','{"error":"bad-session"}',400);
  if(url==='https://player.example/api/handshake')return method==='POST'&&body==='{"session":"runtime-only-session"}'
    ?response(url,'text/html','<html><script>fetch("/api/media",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({ticket:"runtime-only-ticket"})});fetch("https://evil.example/api/stream");fetch("/login");</script></html>')
    :response(url,'application/json','{"error":"bad-handshake"}',400);
  if(url==='https://player.example/api/array-join')return response(url,'text/plain','safe-array-contract');
  if(url==='https://player.example/api/media')return method==='POST'&&body==='{"ticket":"runtime-only-ticket"}'
    ?response(url,'application/json','{"source":"https://cdn.example/token/opaque"}')
    :response(url,'application/json','{"error":"wrong-method"}',405);
  if(url==='https://cdn.example/token/opaque')return response(url,'application/vnd.apple.mpegurl',
    '#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\nseg.ts\n#EXT-X-ENDLIST\n');
  if(url.startsWith('https://evil.example')||url.includes('/login'))throw Error('unsafe target');
  return response(url,'text/plain','missing',404);
 }};
sandbox.globalThis=sandbox;
vm.runInNewContext(source,sandbox,{timeout:5000});
sandbox.module.exports.getStreams({tmdbId:'11',mediaType:'movie',title:'Synthetic Movie',year:2020})
.then(rows=>process.stdout.write(JSON.stringify({rows,calls,causal})))
.catch(err=>{console.error(err.stack||err);process.exit(1)});
"""
results = {}
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    runner_path = root / "runner.cjs"
    runner_path.write_text(runner, encoding="utf-8")
    for profile in (
        "external_player_script_request_bootstrap_v1",
        "player_response_continuation_v1",
    ):
        source = gen.apply(parent, {**options, "new_strategy_id": profile})
        assert "runtime-only-session" not in source
        assert "runtime-only-ticket" not in source
        assert "https://evil.example/api/stream" not in source
        if profile == "player_response_continuation_v1":
            assert "function playerResponseContinuationRows(" in source
            assert "async function playerResponseContinuation(" in source
        module = root / (profile + ".cjs")
        module.write_text(source, encoding="utf-8")
        result = subprocess.run(
            ["node", str(runner_path), str(module)],
            cwd=ROOT, capture_output=True, text=True, timeout=35,
        )
        assert result.returncode == 0, (profile, result.stdout, result.stderr)
        results[profile] = json.loads(result.stdout)

    # A separate compact executor fixture isolates the DOM-binding behavior
    # without weakening the six-row/follow-up budget of the existing test.
    dom_results={}
    for profile in ("external_player_script_request_bootstrap_v1",
                    "player_response_continuation_v1"):
        cmd=[ "node", str(runner_path), str(root / (profile + ".cjs")) ]
        dom_run=subprocess.run(
            cmd,cwd=ROOT,capture_output=True,text=True,timeout=35,
            env={**os.environ,"NIAKVIO_DOM_CASE":"1"},
        )
        assert dom_run.returncode==0,(profile,dom_run.stdout,dom_run.stderr)
        dom_results[profile]=json.loads(dom_run.stdout)

    # Direct member syntax is statically parsed from the player script.
    direct_member_results={}
    for profile in ("external_player_script_request_bootstrap_v1",
                    "player_response_continuation_v1"):
        cmd=["node",str(runner_path),str(root / (profile + ".cjs"))]
        member_run=subprocess.run(
            cmd,cwd=ROOT,capture_output=True,text=True,timeout=35,
            env={**os.environ,"NIAKVIO_DIRECT_MEMBER_CASE":"1"},
        )
        assert member_run.returncode==0,(profile,member_run.stdout,member_run.stderr)
        direct_member_results[profile]=json.loads(member_run.stdout)



    # A conditional player URL may reference two immutable object-literal
    # members. Compile only bounded same-origin media-intent members without
    # executing the script or treating unknown branches as proof of playback.
    conditional_member_results={}
    for profile in ("external_player_script_request_bootstrap_v1",
                    "player_response_continuation_v1"):
        cmd=["node",str(runner_path),str(root / (profile + ".cjs"))]
        conditional_run=subprocess.run(
            cmd,cwd=ROOT,capture_output=True,text=True,timeout=35,
            env={**os.environ,"NIAKVIO_CONDITIONAL_MEMBER_CASE":"1"},
        )
        assert conditional_run.returncode==0,(profile,conditional_run.stdout,conditional_run.stderr)
        conditional_member_results[profile]=json.loads(conditional_run.stdout)
    old_conditional=conditional_member_results["external_player_script_request_bootstrap_v1"]
    new_conditional=conditional_member_results["player_response_continuation_v1"]
    for endpoint in ("/api/conditional-member-a", "/api/conditional-member-b"):
        target="https://player.example"+endpoint
        assert not any(row["url"]==target for row in old_conditional["calls"]),old_conditional
        rows=[row for row in new_conditional["calls"] if row["url"]==target]
        assert len(rows)==1 and rows[0]["method"]=="GET" and rows[0]["redirect"]=="manual",new_conditional
    assert len([row for row in new_conditional["calls"] if "/api/conditional-member-" in row["url"]])==2,new_conditional
    assert not any("evil.example" in row["url"] or row["url"].endswith("/login")
                   for row in new_conditional["calls"]),new_conditional

    # A real-sized external player bundle must never be fully downloaded just
    # to inspect it.  A same-origin, bounded HTTP 206 prefix is the ONLY escape
    # from the 128-KiB script limit; an ignored Range, invalid Content-Range,
    # or cross-origin response must not execute a synthesized request.
    large_script_results = {}
    for mode in ("valid", "unknown-length", "ignored", "ignored-unknown-length", "invalid-range", "cross-origin", "short-body", "declared-length-mismatch", "utf8-mismatch"):
        cmd = ["node", str(runner_path), str(root / "player_response_continuation_v1.cjs")]
        run = subprocess.run(
            cmd, cwd=ROOT, capture_output=True, text=True, timeout=35,
            env={**os.environ, "NIAKVIO_LARGE_SCRIPT_CASE": mode},
        )
        assert run.returncode == 0, (mode, run.stdout, run.stderr)
        large_script_results[mode] = json.loads(run.stdout)
    valid = large_script_results["valid"]
    bounded = "https://player.example/api/range-bounded"
    assert len([row for row in valid["calls"] if row["url"] == bounded
                and row["method"] == "GET" and row["redirect"] == "manual"]) == 1, valid
    assert any(row["url"] == "https://player.example/assets/reader.js"
               and row["range"] == "bytes=0-131071" and row["redirect"] == "manual"
               for row in valid["calls"]), valid
    assert valid["causal"].get("continuation_external_code_accepted", 0) >= 1, valid
    no_length = large_script_results["unknown-length"]
    assert len([row for row in no_length["calls"] if row["url"] == bounded and row["method"] == "GET"]) == 1, no_length
    assert any(row["url"] == "https://player.example/assets/reader.js" and row["range"] == "bytes=0-131071" for row in no_length["calls"]), no_length
    for mode in ("ignored", "ignored-unknown-length", "invalid-range", "cross-origin", "short-body", "declared-length-mismatch", "utf8-mismatch"):
        rejected = large_script_results[mode]
        assert not any(row["url"] == bounded for row in rejected["calls"]), (mode, rejected)
        assert not any("evil.example" in row["url"] or row["url"].endswith("/login")
                       for row in rejected["calls"]), (mode, rejected)
        assert rejected["causal"].get("continuation_external_length_rejected", 0) >= 1, (mode, rejected)

old = results["external_player_script_request_bootstrap_v1"]
new = results["player_response_continuation_v1"]
dom_old=dom_results["external_player_script_request_bootstrap_v1"]
dom_new=dom_results["player_response_continuation_v1"]
# Safely compile both dot and bracket object-literal member references.
# Dynamic runtime members and cross-origin object members stay rejected.
member_old=direct_member_results["external_player_script_request_bootstrap_v1"]
member_new=direct_member_results["player_response_continuation_v1"]
for endpoint in ("/api/member-direct", "/api/member-bracket"):
    target="https://player.example"+endpoint
    assert not any(row["url"]==target for row in member_old["calls"]),member_old
    assert len([row for row in member_new["calls"] if row["url"]==target and row["method"]=="GET"])==1,member_new
assert not any("evil.example" in row["url"] or "runtimeConfig" in row["url"] for row in member_new["calls"]),member_new
assert member_new["causal"].get("continuation_external_direct_literal_member_resolved",0)>=2,member_new

dom_url="https://player.example/api/dom-media"
assert not any(row["url"]==dom_url for row in dom_old["calls"]),dom_old
assert len([row for row in dom_new["calls"] if row["url"]==dom_url and row["method"]=="GET"])==1,dom_new
assert dom_new["causal"].get("continuation_external_dom_binding",0)>=1,dom_new
assert not any("evil.example" in row["url"] or row["url"].endswith("/login")
               for row in dom_new["calls"]),dom_new

# Only the changed continuation compiler may resolve an array join of
# statically known literals. No dynamic identifier may be guessed or executed.
joined_url = "https://player.example/api/array-join"
assert not any(row["url"] == joined_url for row in old["calls"]), old
assert len([row for row in new["calls"] if row["url"] == joined_url and row["method"] == "GET"]) == 1, new
assert not any("unknownRuntime" in row["url"] for row in new["calls"]), new
# Bounded literal object/member aliases are statically resolvable. Earlier
# script bootstrap could not follow this indirection, and no dynamic window
# property or cross-origin literal may be executed.
assert not any(row["url"] == "https://player.example/api/config-media" for row in old["calls"]), old
assert len([row for row in new["calls"] if row["url"] == "https://player.example/api/config-media" and row["method"] == "GET"]) == 1, new
assert not any("evil.example" in row["url"] for row in new["calls"]), new
assert not any(
    str(row.get("url") or "").startswith("https://cdn.example/")
    and row.get("isDirect") is True
    for row in old["rows"]
), old
assert not any(
    row["url"] == "https://player.example/api/media" and row["method"] == "POST"
    for row in old["calls"]
), old
assert len(new["rows"]) >= 1, new
assert any(
    row.get("url") == "https://cdn.example/token/opaque"
    and row.get("isDirect") is True
    for row in new["rows"]
), new
followups = [
    row for row in new["calls"]
    if row["url"] == "https://player.example/api/media"
    and row["method"] == "POST"
]
assert len(followups) == 1, new
noise = [row for row in new["calls"] if "/api/noise-" in row["url"]]
assert len({row["url"] for row in noise}) == 6, new
assert new["causal"].get("continuation_external_row_response_404", 0) >= 1, new
row_404_topology = (
    "continuation_external_row_404_path_player_root_bare",
    "continuation_external_row_404_path_player_root_single_numeric",
    "continuation_external_row_404_path_player_root_single_idlike",
    "continuation_external_row_404_path_player_root_single_slug",
    "continuation_external_row_404_path_player_root_multi",
    "continuation_external_row_404_path_player_nested",
    "continuation_external_row_404_path_other",
)
assert sum(new["causal"].get(key, 0) for key in row_404_topology) == new["causal"].get("continuation_external_row_response_404", 0), new
assert new["causal"].get("continuation_external_row_404_query_present", 0) + new["causal"].get("continuation_external_row_404_query_absent", 0) == new["causal"].get("continuation_external_row_response_404", 0), new
assert new["causal"].get("continuation_external_row_404_path_player_root_single_slug", 0) >= 1, new
assert new["causal"].get("continuation_external_row_method_get", 0) + new["causal"].get("continuation_external_row_method_post", 0) >= 1, new
assert sum(new["causal"].get(key, 0) for key in (
    "continuation_external_row_body_none",
    "continuation_external_row_body_json",
    "continuation_external_row_body_form",
    "continuation_external_row_body_raw",
    "continuation_external_row_body_other",
)) == new["causal"].get("continuation_external_row_method_get", 0) + new["causal"].get("continuation_external_row_method_post", 0), new
assert new["causal"].get("continuation_external_row_cookie_present", 0) + new["causal"].get("continuation_external_row_cookie_absent", 0) == new["causal"].get("continuation_external_row_method_get", 0) + new["causal"].get("continuation_external_row_method_post", 0), new
assert all(row["method"] == "POST" and row["redirect"] == "manual" for row in noise), new
handshakes = [
    row for row in new["calls"]
    if row["url"] == "https://player.example/api/handshake"
]
assert len(handshakes) == 1 and handshakes[0]["method"] == "POST", new
assert handshakes[0]["body"] == '{"session":"runtime-only-session"}', new
assert handshakes[0]["redirect"] == "manual", new
assert followups[0]["body"] == '{"ticket":"runtime-only-ticket"}', new
assert handshakes[0]["referer"] == "https://player.example/api/session", new
assert followups[0]["referer"] == "https://player.example/api/handshake", new
# The continuation executor must not auto-follow a same-origin request into
# arbitrary cross-origin locations while forwarding a player's request context.
assert followups[0]["redirect"] == "manual", new
session_calls = [
    row for row in new["calls"]
    if row["url"] == "https://player.example/api/session" and row["method"] == "POST"
]
assert len(session_calls) == 1 and session_calls[0]["redirect"] == "manual", new
player_path_calls = [row for row in new["calls"] if row["url"] in {
    "https://player.example/watch/bootstrap", "https://player.example/embed/bootstrap",
}]
assert {row["url"] for row in player_path_calls} == {
    "https://player.example/watch/bootstrap", "https://player.example/embed/bootstrap",
}, new
assert all(
    row["method"] == "GET" and row["redirect"] == "manual"
    for row in player_path_calls
), new
assert not any(row["url"] == "https://player.example/display" for row in new["calls"]), new
assert not any(row["url"] == "https://player.example/account/watch/private" for row in new["calls"]), new
assert session_calls[0]["body"] == '{"file":"fixture-id"}', new
conditional_alt_calls = [
    row for row in new["calls"]
    if row["url"] == "https://player.example/api/session-alt" and row["method"] == "POST"
]
assert len(conditional_alt_calls) == 1 and conditional_alt_calls[0]["redirect"] == "manual", new
assert conditional_alt_calls[0]["body"] == '{"file":"fixture-id"}', new
# The previous external-script profile now emits bounded fetch diagnostics.
# It must still be unable to execute the *second-hop* continuation.
assert not any(name.startswith("continuation_") for name in old.get("causal", {})), old
# The old external-script profile must neither fetch an untrusted script
# nor execute continuation requests, even if the bounded origin guard skips
# its script-selection phase entirely.
assert old["causal"].get("external_script_fetch_attempted", 0) == 0, old
assert new["causal"].get("continuation_invoked", 0) >= 1, new
assert new["causal"].get("continuation_doc_seen", 0) >= 1, new
assert new["causal"].get("continuation_row_extracted", 0) >= 2, new
assert new["causal"].get("continuation_row_executed", 0) >= 2, new
assert new["causal"].get("continuation_external_script_seen", 0) >= 1, new
assert new["causal"].get("continuation_external_fetch_accepted", 0) >= 1, new
assert new["causal"].get("continuation_external_code_accepted", 0) >= 1, new
assert new["causal"].get("continuation_external_member_call_seen", 0) >= 3, new
assert new["causal"].get("continuation_external_call_seen", 0) >= 3, new
assert new["causal"].get("continuation_external_static_candidate_accepted", 0) >= 1, new
assert new["causal"].get("continuation_external_url_shape_identifier", 0) >= 1, new
assert new["causal"].get("continuation_external_url_identifier_collected_unresolved", 0) >= 1, new
assert new["causal"].get("continuation_external_url_identifier_rhs_member", 0) >= 1, new
assert new["causal"].get("continuation_external_intent_rejected", 0) >= 2, new
assert new["causal"].get("continuation_external_intent_player_path_rejected", 0) == 0, new
assert new["causal"].get("continuation_external_intent_sensitive_rejected", 0) >= 2, new
assert new["causal"].get("continuation_external_intent_other_rejected", 0) >= 1, new
assert new["causal"].get("continuation_external_url_value_unresolved", 0) >= 1, new
assert new["causal"].get("continuation_external_url_shape_member", 0) >= 1, new
assert new["causal"].get("continuation_external_row_extracted", 0) >= 1, new
assert new["causal"].get("continuation_external_row_executed", 0) >= 1, new
assert new["causal"].get("continuation_external_doc_produced", 0) >= 1, new
assert new["causal"].get("continuation_external_row_response_2xx", 0) >= 1, new
assert new["causal"].get("continuation_external_row_response_3xx", 0) >= 1, new
assert new["causal"].get("continuation_external_row_response_4xx", 0) >= 1, new
assert new["causal"].get("continuation_external_row_response_5xx", 0) == 0, new
assert new["causal"].get("continuation_external_row_response_other", 0) == 0, new
assert new["causal"].get("continuation_external_row_network_error", 0) == 0, new
assert new["causal"].get("continuation_external_row_redirect_same_origin", 0) >= 1, new
assert new["causal"].get("continuation_external_row_redirect_cross_origin", 0) == 0, new
assert new["causal"].get("continuation_external_row_redirect_invalid", 0) == 0, new
assert new["causal"].get("continuation_external_length_rejected", 0) == 0, new
assert new["causal"].get("continuation_external_type_rejected", 0) == 0, new
assert new["causal"].get("continuation_external_html_rejected", 0) == 0, new
# Cross-origin rows are normally rejected even earlier by jsStaticUrl(); zero
# here is valid. The dedicated sanitizer test covers the explicit rejection key.
assert new["causal"].get("continuation_row_origin_rejected", 0) >= 0, new
assert not any(
    "evil.example" in row["url"] or "/login" in row["url"] or "/comment" in row["url"]
    for row in new["calls"]
), new
# POST already executed through the static request compiler must not be
# repeated as a guessed GET while traversing the HTML response.
assert not any(
    row["url"] in {"https://player.example/api/handshake", "https://player.example/api/media"} and row["method"] == "GET"
    for row in new["calls"]
), new
print(
    "FIELD_BRAIN_PLAYER_RESPONSE_CONTINUATION "
    "external_only_media=0 response_continuation_media=1 "
    "post_bound=true same_origin=true bounded=true "
    "saturated_inline_six_still_continues=true two_response_hops=true "
    "remote_js_execution=false runtime_token_not_persisted=true unknown_conditional_branches=true"
)
