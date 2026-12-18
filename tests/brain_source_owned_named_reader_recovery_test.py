#!/usr/bin/env python3
"""The generated Brain (not an override) must enumerate all source-owned named
readers, return only MIME-proven media and preserve exact TMDB/IMDb bindings.

This is a deterministic mocked-network *candidate execution* test, not a live
provider or Android TV playback certification. No remote JS gets executed.
"""
from __future__ import annotations

import importlib.util
import ast
from urllib.parse import urlparse
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "source_owned_named_reader_generator",
    ROOT / "scripts" / "adaptive_runtime" / "runtime_recovery_generator.py",
)
assert spec and spec.loader
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)

registry = json.loads((ROOT / "provider-hubs.json").read_text())
corsflix = registry["providers"]["corsflix"]
assert corsflix["direct_candidates"][0].rstrip("/") == "https://watch.corsflix.net"
assert not any("fmhy" in url or "linkmap" in url for url in corsflix["direct_candidates"])

# Execute the actual Brain-to-generator registry bridge, not a hardcoded
# Corsflix origin in test configuration or an obsolete Server 16 override.
bridge_ast = ast.parse((ROOT / "scripts" / "adaptive_runtime" / "runtime_repair.py").read_text())
bridge = next(node for node in bridge_ast.body
              if isinstance(node, ast.FunctionDef)
              and node.name == "_curated_source_reader_origins")
bridge_ns = {"json": json, "ROOT": ROOT, "urlparse": urlparse,
             "INFRASTRUCTURE_HOSTS": set()}
exec(compile(ast.Module(body=[bridge], type_ignores=[]), "<real-brain-source-bridge>", "exec"),
     bridge_ns)
origins = bridge_ns["_curated_source_reader_origins"]("corsflix")
assert origins[0] == "https://watch.corsflix.net", origins
assert not any("fmhy" in value or "linkmap" in value for value in origins), origins
assert bridge_ns["_curated_source_reader_origins"]("not-a-provider") == []

parent = "module.exports={getStreams:async function(){return []}};"
cfg = {
    "provider_name": "Current Reader Fixture",
    "base_url": "https://legacy.example",
    "source_reader_origins": [
        "https://current.example", "https://legacy.example",
    ],
    "types": ["movie"],
    "search_paths": [],
    "direct_paths": [],
    "request_recipes": [],
    "scripted_request_mining": True,
    "document_request_mining": False,
    "max_reader_attempts": 24,
    "max_pages": 8,
    "max_embeds": 24,
    "max_depth": 3,
    "timeout_ms": 1800,
}
generated = generator.apply(parent, cfg)
assert "sourceOwnedNamedReaderRecovery" in generated
assert "sourceOwnedNamedReaderRows" in generated
# The exact source origin is proven by parsed live-call assertions below,
# not by a substring match (which would accept current.example.evil).
assert "https://watch.corsflix.net" not in generated
assert "https://reader16.example" not in generated

runner = r"""
const vm = require('vm'), fs=require('fs');
const program=fs.readFileSync(process.argv[2],'utf8');
const mode=process.argv[3] || 'positive', calls=[], events={};
const names=[
 'Rive','VidLink','Primewire','Videasy','SuperEmbed','FilmKu',
 'NontonGo','AutoEmbed','2Embed','VidSrc 1','VidSrc 2','VidSrc 3',
 'Vidsrc 4','MoviesAPI','French','Russian','Spanish','Warezcdn'
];
function response(url,type,body,status=200) {
 const headers={get:k=>k.toLowerCase()==='content-type'?type:null,getSetCookie:()=>[]};
 const bytes=body instanceof Uint8Array?body:new Uint8Array(Buffer.from(String(body)));
 return {ok:status>=200&&status<300,status,url,headers,
  text:async()=>String(body),json:async()=>JSON.parse(String(body)),
  body:{getReader:()=>{let used=false;return{
   read:async()=>{if(used)return{done:true};used=true;return{done:false,value:bytes}},
   cancel:async()=>{},
  }}},
  clone(){return response(url,type,body,status)}};
}
const layout='const config=1;streamingProvider:"Rive";let Z=e=>{let{media_type:a,id:s,imdb_id:n}=e;return['+
 names.map((name,i)=>{
  const movieId=i===15||i===16?'n':'s';
  const base='https://reader'+(i+1)+'.example/'+(movieId==='n'?'embed/imdb/':'embed/movie/');
  return '{title:"'+name+'",source:"tv"!==a?"'+base+'".concat('+movieId+
   '):"https://tv'+(i+1)+'.example/embed/tv/".concat(s),ads:!0}';
 }).join(',')+']};';
const sandbox={
 module:{exports:{}},exports:{}, URL, URLSearchParams, AbortController,
 setTimeout, clearTimeout, Uint8Array,
 __nuvioBrainCausalEvent:(name)=>{events[name]=(events[name]||0)+1;return true},
 fetch:async(input,init={})=>{
  const url=String(input);calls.push(url);
  /* Simulate the real worker's shared 30-fetch cap, where dense early
     iframes used to starve a late genuinely readable named source. */
  if(mode==='budgeted-late-reader'&&calls.length>30)
   return response(url,'text/html','worker network budget exhausted',503);
  if(url.startsWith('https://api.themoviedb.org/'))return response(url,'application/json',
   JSON.stringify((mode==='no-title'||mode==='native-positional')?{}:{title:'Synthetic Title',release_date:'2026-07-29',external_ids:
     (mode==='no-imdb'||mode==='no-imdb-site')?{}:{imdb_id:'tt22084616'}}));
  /* Site-owned movie record, never player/CDN identity. */
  if(url==='https://current.example/movies/969681?streaming=true'||
     url==='https://current.example/movies/969681-synthetic-title?streaming=true'){
   if(mode==='slug-required'&&url==='https://current.example/movies/969681?streaming=true')
    return response(url,'text/html','No route',404);
   if(mode==='identity-challenge')return response(url,'text/html',
     '<html><title>Quick check</title>enable cookies and JavaScript</html>');
   const siteId=mode==='identity-wrong-page'?969682:969681;
   const siteImdb=mode==='identity-imdb-mismatch'?'tt99999999':
     mode==='no-imdb-site'?null:'tt22084616';
   const work=JSON.stringify({id:siteId,imdb_id:siteImdb,
     original_title:'Synthetic Title'}).replace(/"/g,'\\"');
   const ld='<script type="application/ld+json">'+
     JSON.stringify({'@context':'https://schema.org','@type':'Movie',name:'Synthetic Title'})+
     '</script>';
   const record=mode==='identity-path-echo-only'?
     '<a href="/movies/969681-synthetic-title">just echoed route</a>':
     '<script>self.__next_f.push('+work+')</script>';
   return response(url,'text/html',
     '<html><head><title>Synthetic Title - Current</title>'+ld+
     '</head><body><h1>Synthetic Title</h1>'+record+'</body></html>');
  }
  if(url==='https://current.example/')return response(url,'text/html',
    mode==='blocked-root'?'Blocked':'<html><script src="/_next/static/chunks/app/layout-proofabc123.js"></script>'+
    '<script src="https://evil.example/extra.js"></script></html>',
    mode==='blocked-root'?451:200);
  if(url==='https://current.example/_next/static/chunks/app/layout-proofabc123.js')
    return response(url,'application/javascript',
      mode==='unrelated-script'?layout.replace('streamingProvider:"Rive"','cardName:"Rive"'):layout);
  if(url==='https://legacy.example/')return response(url,'text/html','<html>no readers</html>');
  if(/^https:\/\/reader\d+\.example\/embed\/(?:movie\/969681|imdb\/tt22084616)$/.test(url)){
   const idx=+(url.match(/reader(\d+)\.example/)||[])[1];
   if(mode==='budgeted-late-reader'){
    if(idx===18)return response(url,'text/html',
      '<video data-src="https://media.example/opaque-18"></video>');
    if(idx<=4)return response(url,'text/html',
      '<div>'+Array.from({length:18},(_,k)=>
       '<iframe src="https://nested.example/player/'+idx+'/'+(k+1)+'"></iframe>').join('')+
      '</div>');
    return response(url,'text/html','<div>offline reader</div>');
   }
   if(idx===2&&mode==='explicit-player-link')return response(url,'text/html',
     '<a class="player-selector" href="https://nested.example/player/2/trusted">Watch</a>');
   if(idx===2&&mode==='offtopic-links')return response(url,'text/html',
     '<div class="reader"><p>Available choices</p>'+
     Array.from({length:28},(_,k)=>
      '<a href="https://documents'+k+'.example/video/reference-guide">Guide</a>').join('')+
     '<iframe src="https://nested.example/player/2/trusted"></iframe></div>');
   if(idx===2&&mode==='fake-extension')return response(url,'text/html',
     '<a href="https://media.example/false.m3u8">not a stream</a>');
   if(idx===2&&mode.startsWith('hls-'))return response(url,'text/html',
     '<div>player</div><video data-src="https://media.example/master.m3u8"></video>');
   if(idx===2&&mode.startsWith('dash-webm'))return response(url,'text/html',
     '<div>player</div><video data-src="https://media.example/master-webm.mpd"></video>');
   if(idx===2&&mode.startsWith('dash-'))return response(url,'text/html',
     '<div>player</div><video data-src="https://media.example/master.mpd"></video>');
   if(mode==='dense')return response(url,'text/html',
     '<div class="player">'+Array.from({length:18},(_,k)=>
      '<iframe src="https://nested.example/player/'+idx+'/'+(k+1)+'"></iframe>').join('')+
     '</div>');
   if(idx===2||idx===16) return response(url,'text/html',
     '<div>player</div><video data-src="https://media.example/opaque-'+idx+'"></video>');
   return response(url,'text/html','<div>not ready</div>');
  }
  if(url==='https://media.example/master.m3u8')return response(url,
   'application/vnd.apple.mpegurl','#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=2000000\nchild.m3u8\n');
  if(url==='https://media.example/child.m3u8')return response(url,
   'application/vnd.apple.mpegurl','#EXTM3U\n#EXT-X-TARGETDURATION:5\n#EXTINF:5,\nsegment.ts\n');
  if(url==='https://media.example/segment.ts'){
   if(mode==='hls-410')return response(url,'text/plain','gone',410);
   const payload=new Uint8Array(377);payload[0]=71;payload[188]=71;payload[376]=71;
   return response(url,'video/mp2t',payload,206);
  }
  if(url==='https://nested.example/player/2/trusted')return response(url,
    'text/html','<video data-src="https://media.example/opaque-2"></video>');
  if(/^https:\/\/documents\d+\.example\//.test(url))return response(url,
    'text/html','<h1>Unrelated docs</h1>');
  if(url.startsWith('https://nested.example/player/'))return response(url,
    'text/html','<div>no source</div>');
  if(url==='https://media.example/master-webm.mpd')return response(url,
   'application/dash+xml','<MPD><Period><Representation id="v1"/>'+
   '<SegmentTemplate initialization="init-$RepresentationID$.webm" ' +
   'media="seg-$Number$.webm" startNumber="1" /></Period></MPD>');
  if(url==='https://media.example/init-v1.webm'){
   const payload=new Uint8Array(32);
   payload.set(mode==='dash-webm-bad-init'?[31,67,182,117]:[26,69,223,163],0);
   return response(url,'video/webm',payload,206);
  }
  if(url==='https://media.example/seg-1.webm'){
   if(mode==='dash-webm-410')return response(url,'text/plain','gone',410);
   const payload=new Uint8Array(32);payload.set([31,67,182,117],0);
   return response(url,'video/webm',payload,206);
  }
  if(url==='https://media.example/master.mpd')return response(url,
   'application/dash+xml','<MPD><Period><Representation id="v1"/>'+
   '<SegmentTemplate initialization="init-$RepresentationID$.mp4" '+
   'media="seg-$Number$.m4s" startNumber="1" /></Period></MPD>');
  if(url==='https://media.example/init-v1.mp4'){
   const payload=new Uint8Array(32);payload.set([102,116,121,112],4);
   return response(url,'video/mp4',payload,206);
  }
  if(url==='https://media.example/seg-1.m4s'){
   if(mode==='dash-410')return response(url,'text/plain','gone',410);
   const payload=new Uint8Array(32);payload.set([109,111,111,102],4);
   return response(url,'video/mp4',payload,206);
  }
  if(url==='https://media.example/existing')return response(url,'video/mp4','',206);
  if(url.startsWith('https://media.example/opaque-')){
   if(mode==='bad-video-mime'||mode==='empty-video-mime'){
    const idx=+(url.match(/opaque-(\d+)/)||[])[1];
    if(idx===2)return response(url,'video/mp4',
      mode==='bad-video-mime'?'<html>not an mp4</html>':'',206);
   }
   const payload=new Uint8Array(32);
   payload.set([0,0,0,24,102,116,121,112],0);
   return response(url,'video/mp4',payload,206);
  }
  if(url==='https://media.example/false.m3u8')return response(url,'text/html',
    '<html>fake media resource</html>');
  if(url.includes('evil.example'))throw Error('foreign script must never load');
  return response(url,'text/html','no source',404);
 }
};
sandbox.globalThis=sandbox;
vm.runInNewContext(program,sandbox,{timeout:6000});
sandbox.module.exports.getStreams.apply(null,mode==='native-positional'?['969681','movie',null,null]:[{
 tmdbId:'969681',mediaType:'movie',title:mode==='no-title'?undefined:'Synthetic Title',year:2026,
}]).then(rows=>process.stdout.write(JSON.stringify({
 rows:rows.map(x=>({name:x.name,url:x.url,isDirect:x.isDirect,
  authority:x.niakvioIdentityAuthority,tmdb:x.niakvioIdentityTmdbId,
  imdb:x.niakvioIdentityImdbId,pageMatched:x.niakvioIdentitySourcePageMatched})),calls,events,
 moduleAdaptive:sandbox.module.exports.getStreams.__nuvioAdaptive===true,
 globalAdaptive:sandbox.getStreams&&sandbox.getStreams.__nuvioAdaptive===true
 }),()=>process.exit(0))).catch(err=>{console.error(err.stack||err);process.exit(1)});
setTimeout(()=>{console.error('source-owned-reader-test-deadline');process.exit(2)},10000);
"""
with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    source_path = root / "generated.cjs"
    runner_path = root / "runner.cjs"
    source_path.write_text(generated, encoding="utf-8")
    runner_path.write_text(runner, encoding="utf-8")
    results = {}
    for mode in ("positive", "blocked-root", "unrelated-script", "no-imdb", "fake-extension",
                 "hls-ok", "hls-410", "dash-ok", "dash-410",
                 "bad-video-mime", "empty-video-mime",
                 "identity-wrong-page", "identity-imdb-mismatch",
                 "identity-path-echo-only", "identity-challenge", "no-imdb-site",
                 "no-title", "native-positional", "slug-required",
                 "dash-webm-ok", "dash-webm-410", "dash-webm-bad-init", "dense",
                 "budgeted-late-reader", "offtopic-links", "explicit-player-link"):
        run = subprocess.run(
            ["node", str(runner_path), str(source_path), mode],
            cwd=ROOT, text=True, capture_output=True, timeout=60,
        )
        assert run.returncode == 0, (mode, run.stdout, run.stderr)
        results[mode] = json.loads(run.stdout)
    # A true nested iframe may be preceded by dozens of unrelated /video
    # article URLs. Those labels are not site-declared player transitions.
    off_topic = results["offtopic-links"]
    assert len(off_topic["rows"]) == 2, off_topic
    assert any("/player/2/trusted" in u for u in off_topic["calls"]), off_topic
    assert not any("documents" in u for u in off_topic["calls"]), off_topic
    assert off_topic["events"].get("source_owned_named_reader_route_budget_exhausted", 0) == 0, off_topic
    assert off_topic["events"].get("source_owned_named_reader_unowned_links_ignored", 0) >= 1, off_topic
    # Conversely a player UI link is legitimate even if not an iframe.
    explicit = results["explicit-player-link"]
    assert len(explicit["rows"]) == 2, explicit
    assert any("/player/2/trusted" in u for u in explicit["calls"]), explicit
    assert not any("documents" in u for u in explicit["calls"]), explicit
    good = results["positive"]
    assert len(good["rows"]) == 2, good
    assert {row["name"] for row in good["rows"]} == {
        "Current Reader Fixture - VidLink", "Current Reader Fixture - Russian"
    }, good
    assert all(row["isDirect"] is True for row in good["rows"]), good
    assert all(row["authority"] == "source-owned-reader-page-tmdb-v1"
               and row["tmdb"] == "969681" and row["imdb"] == "tt22084616"
               and row["pageMatched"] is True for row in good["rows"]), good
    assert good["events"].get("source_owned_named_reader_page_identity_verified") == 1, good
    assert good["events"].get("source_owned_named_reader_attempted") == 18, good
    assert "https://current.example/movies/969681?streaming=true" in good["calls"], good
    # The source-owned short route must not require title/metadata/slug. The
    # real Corsflix site serves /movies/<TMDB> with the same independent ID.
    no_title = results["no-title"]
    assert len(no_title["rows"]) == 2, no_title
    assert no_title["events"].get("source_owned_named_reader_attempted") == 18, no_title
    assert "https://current.example/movies/969681?streaming=true" in no_title["calls"], no_title
    assert not any("synthetic-title?streaming" in u for u in no_title["calls"]), no_title
    assert all(row["tmdb"] == "969681" and row["imdb"] == "tt22084616"
               for row in no_title["rows"]), no_title
    # Official NuvioTV invokes positional getStreams without title/year.
    native_shape = results["native-positional"]
    assert len(native_shape["rows"]) == 2, native_shape
    assert native_shape["events"].get("source_owned_named_reader_attempted") == 18, native_shape
    assert all(row["tmdb"] == "969681" and row["imdb"] == "tt22084616"
               for row in native_shape["rows"]), native_shape
    # Preserve the title-slug fallback for a different source family that
    # rejects the short route. A 404 is not a work-ID match by itself.
    slug_required = results["slug-required"]
    assert len(slug_required["rows"]) == 2, slug_required
    assert "https://current.example/movies/969681?streaming=true" in slug_required["calls"]
    assert "https://current.example/movies/969681-synthetic-title?streaming=true" in slug_required["calls"]

    for case in ("identity-wrong-page", "identity-imdb-mismatch",
                 "identity-path-echo-only", "identity-challenge"):
        bad_page = results[case]
        assert bad_page["rows"] == [], (case, bad_page)
        assert bad_page["events"].get("source_owned_named_reader_page_identity_unverified", 0) >= 1, (case, bad_page)
        assert not any("reader" in u and "/embed/" in u
                       for u in bad_page["calls"]), (case, bad_page)

    assert {row["url"] for row in good["rows"]} == {
        "https://media.example/opaque-2", "https://media.example/opaque-16"
    }, good
    assert len([url for url in good["calls"] if "/embed/movie/" in url and "reader" in url]) == 16, good
    assert len([url for url in good["calls"] if "/embed/imdb/" in url and "reader" in url]) == 2, good
    assert any(urlparse(url).scheme == "https"
               and urlparse(url).hostname == "current.example"
               and urlparse(url).path == "/"
               and not urlparse(url).query
               for url in good["calls"]), good
    assert any(urlparse(url).scheme == "https"
               and urlparse(url).hostname == "current.example"
               and urlparse(url).path == "/_next/static/chunks/app/layout-proofabc123.js"
               and not urlparse(url).query
               for url in good["calls"]), good
    assert not any("evil.example" in url for url in good["calls"]), good
    assert results["blocked-root"]["rows"] == [], results["blocked-root"]
    assert results["unrelated-script"]["rows"] == [], results["unrelated-script"]
    # The hosting film page independently carries IMDb: use it to enumerate
    # the IMDb-named readers even if the TMDB external_ids API returned none.
    from_site = results["no-imdb"]
    assert len(from_site["rows"]) == 2, from_site
    assert all(row["tmdb"] == "969681" and row["imdb"] == "tt22084616"
               and row["pageMatched"] is True for row in from_site["rows"]), from_site
    assert all(any("reader" + str(k) + ".example/embed/imdb/tt22084616" in u
                   for u in from_site["calls"]) for k in (16, 17)), from_site
    # With no independently observed IMDb in EITHER source, omit only those
    # reader URLs. An empty crosswalk must never generate fake IMDb IDs.
    no_crosswalk = results["no-imdb-site"]
    assert len(no_crosswalk["rows"]) == 1, no_crosswalk
    assert all("reader16" not in u and "reader17" not in u
               for u in no_crosswalk["calls"]), no_crosswalk
    assert len(results["fake-extension"]["rows"]) == 1, results["fake-extension"]
    assert results["fake-extension"]["rows"][0]["name"] == "Current Reader Fixture - Russian"
    for case in ("bad-video-mime", "empty-video-mime"):
        fake = results[case]
        assert len(fake["rows"]) == 1, (case, fake)
        assert fake["rows"][0]["name"] == "Current Reader Fixture - Russian", (case, fake)
        assert not any(row["url"].endswith("opaque-2") for row in fake["rows"]), (case, fake)
    assert not any(row["url"].endswith("false.m3u8") for row in results["fake-extension"]["rows"])
    for kind in ("hls", "dash"):
        ok, denied = results[kind + "-ok"], results[kind + "-410"]
        assert len(ok["rows"]) == 2, (kind, ok)
        assert any(row["url"].endswith("master.m3u8" if kind == "hls" else "master.mpd")
                   for row in ok["rows"]), (kind, ok)
        assert ok["events"].get("source_owned_named_reader_manifest_segment_verified") == 1, (kind, ok)
        assert len(denied["rows"]) == 1, (kind, denied)
        assert denied["rows"][0]["name"] == "Current Reader Fixture - Russian", (kind, denied)
        assert denied["events"].get("source_owned_named_reader_manifest_segment_unverified") == 1, (kind, denied)

    # A DASH WebM SegmentTemplate has EBML initialization and Cluster
    # media chunks. The Cluster is not a standalone initialization.
    webm = results["dash-webm-ok"]
    assert len(webm["rows"]) == 2, webm
    assert any(row["url"].endswith("master-webm.mpd") for row in webm["rows"]), webm
    for denied_kind in ("dash-webm-410", "dash-webm-bad-init"):
        denied = results[denied_kind]
        assert len(denied["rows"]) == 1, (denied_kind, denied)
        assert denied["rows"][0]["name"] == "Current Reader Fixture - Russian", denied
        assert denied["events"].get("source_owned_named_reader_manifest_segment_unverified") == 1, denied

    # Every reader receives its own bounded recursive traversal; a dense
    # reader must not consume the entire cohort's budget or hide IMDb readers.
    dense = results["dense"]
    assert dense["rows"] == [], dense
    assert dense["events"].get("source_owned_named_reader_attempted") == 18, dense
    assert dense["events"].get("source_owned_named_reader_route_budget_exhausted") == 18, dense
    assert len(dense["calls"]) <= 230, len(dense["calls"])
    assert len([u for u in dense["calls"] if "nested.example/player/" in u]) <= 18 * 12, dense
    assert all(any("reader" + str(k) + ".example/embed/" in u for u in dense["calls"])
               for k in range(1, 19)), dense

    # Real worker cap=30: all 18 reader documents must have a chance before
    # any dense early iframe consumes the remaining shared budget. A valid
    # late direct-media reader must not be starved by unrelated siblings.
    fair = results["budgeted-late-reader"]
    assert len(fair["rows"]) == 1, fair
    assert fair["rows"][0]["name"] == "Current Reader Fixture - Warezcdn", fair
    assert fair["rows"][0]["url"] == "https://media.example/opaque-18", fair
    head_requests = [i for i,u in enumerate(fair["calls"])
                     if any("reader" + str(k) + ".example/embed/" in u
                            for k in range(1,19))]
    nested_requests = [i for i,u in enumerate(fair["calls"])
                       if "nested.example/player/" in u]
    assert len(head_requests) == 18, fair
    assert not nested_requests or max(head_requests) < min(nested_requests), fair
    # The mock records refused attempted requests after its 30-fetch cap,
    # unlike the real worker which stops them. The accepted terminal must
    # therefore have been contacted/verified BEFORE request 30.
    assert fair["calls"][:30].count("https://media.example/opaque-18") == 2, fair
    assert fair["events"].get("source_owned_named_reader_attempted") == 18, fair

    # Deep Repair may intentionally spend a larger budget. The default must
    # bound production reader exploration without silently forbidding the
    # previously exhaustive candidate investigation when explicitly enabled.
    exhaustive_cfg = dict(cfg, max_reader_route_visits=24)
    exhaustive_path = root / "generated_dense_exhaustive.cjs"
    exhaustive_path.write_text(generator.apply(parent, exhaustive_cfg), encoding="utf-8")
    exhaustive_run = subprocess.run(
        ["node", str(runner_path), str(exhaustive_path), "dense"],
        cwd=ROOT, text=True, capture_output=True, timeout=60,
    )
    assert exhaustive_run.returncode == 0, (
        exhaustive_run.stdout, exhaustive_run.stderr
    )
    exhaustive = json.loads(exhaustive_run.stdout)
    assert exhaustive["events"].get("source_owned_named_reader_attempted") == 18, exhaustive
    assert exhaustive["events"].get("source_owned_named_reader_route_budget_exhausted", 0) == 0, exhaustive
    assert len(exhaustive["calls"]) > len(dense["calls"]) + 100, (
        len(exhaustive["calls"]), len(dense["calls"])
    )

    # Exercise the CURRENT manifest-selected published provider bytes, not a
    # synthetic parent alone. Generated Core has a request-token owner and a
    # global getStreams alias. Overwriting that global with a newly decorated
    # CommonJS export causes reentrant supersession before Next.js layout read.
    current_manifest = json.loads((ROOT / "manifest.json").read_text())
    published_row = next(row for row in current_manifest["scrapers"]
                         if str(row.get("id", "")).casefold() == "corsflix")
    published_relative_path = str(published_row["filename"])
    assert published_relative_path.startswith("providers/corsflix--nuvio--")
    published_source = (ROOT / published_relative_path).read_text()
    assert "nuvio_provider_superseded" in published_source
    published_cfg = dict(cfg, base_url="https://corsflix.gd",
                         source_reader_origins=["https://current.example"])
    published_program = generator.apply(published_source, published_cfg)
    # Inspect only the appended generic code, not Core's preceding wrappers.
    assert "g.getStreams=module.exports.getStreams" not in published_program[len(published_source):]
    published_path = root / "generated_from_current_published.cjs"
    published_path.write_text(published_program, encoding="utf-8")
    # Compile the exact generated bytes from the manifest-selected published
    # provider. This smoke is intentionally static: a full managed runtime
    # requires the real worker and cannot be simulated by this tiny VM.
    checked = subprocess.run(
        ["node", "--check", str(published_path)], cwd=ROOT, text=True,
        capture_output=True, timeout=12,
    )
    assert checked.returncode == 0, (checked.stdout, checked.stderr)

    # A generic Core-like parent deliberately publishes one function through
    # both the CommonJS and global entrypoints. Brain must wrap the CommonJS
    # one without replacing the global request-token owner. This test catches
    # exactly the previous alias-induced reentry.
    dual_parent = (
        "async function coreGetStreams(){return [];}"
        "coreGetStreams.__coreRequestOwner=true;"
        "module.exports.getStreams=coreGetStreams;"
        "globalThis.getStreams=coreGetStreams;"
    )
    dual_path = root / "generated_dual_core.cjs"
    dual_path.write_text(generator.apply(dual_parent, cfg), encoding="utf-8")
    dual_run = subprocess.run(
        ["node", str(runner_path), str(dual_path), "positive"],
        cwd=ROOT, text=True, capture_output=True, timeout=12,
    )
    assert dual_run.returncode == 0, (dual_run.stdout, dual_run.stderr)
    dual = json.loads(dual_run.stdout)
    assert dual["moduleAdaptive"] is True, dual
    assert dual["globalAdaptive"] is False, dual
    assert dual["events"].get("source_owned_named_reader_attempted") == 18, dual
    assert len(dual["rows"]) == 2, dual

    # The previously successful native result used to return before the
    # source-owned 18-reader fanout ran at all. The new Brain must retain it
    # while independently discovering two more MIME-proven terminals.
    existing = (
        "module.exports={getStreams:async function(){return "
        "[{name:'Original Native',url:'https://media.example/existing',"
        "headers:{Referer:'https://legacy.example/'}}]}};"
    )
    native_path = root / "generated_with_native.cjs"
    native_path.write_text(generator.apply(existing, cfg), encoding="utf-8")
    native_run = subprocess.run(
        ["node", str(runner_path), str(native_path), "native-plus-readers"],
        cwd=ROOT, text=True, capture_output=True, timeout=60,
    )
    assert native_run.returncode == 0, (native_run.stdout, native_run.stderr)
    combined = json.loads(native_run.stdout)
    assert len(combined["rows"]) == 3, combined
    assert {row["url"] for row in combined["rows"]} == {
        "https://media.example/existing",
        "https://media.example/opaque-2",
        "https://media.example/opaque-16",
    }, combined
    assert combined["rows"][0]["name"] == "Original Native", combined
    assert len([u for u in combined["calls"] if "/embed/movie/" in u and "reader" in u]) == 16, combined
    assert len([u for u in combined["calls"] if "/embed/imdb/" in u and "reader" in u]) == 2, combined
# The generated rows must survive managed worker sanitization and be
# recognized by Nuvio's identity validator without trusting CDN titles.
identity_contract = subprocess.run(
    ["node", str(ROOT / "tests/brain_source_owned_movie_page_identity_test.cjs")],
    cwd=ROOT, text=True, capture_output=True, timeout=40,
)
assert identity_contract.returncode == 0, (
    identity_contract.stdout, identity_contract.stderr
)
print(identity_contract.stdout.strip())

print("FIELD_BRAIN_NAMED_SOURCE_FANOUT declared=18 executed=18 "
      "terminal_mime_proven=2 imdb_scoped=true tmdb_only_movie_route=true "
      "slug_fallback=true nuvio_tv_positional_args=true site_imdb_crosswalk=true unknown_imdb_skips=2 "
      "foreign_scripts_blocked=true challenge_blocked=true "
       "native_plus_named=3 native_preserved=true "
       "segment_verified_hls_dash_mock=true manifest_410_rejected=true "
       "dash_webm_cluster_verified=true bounded_dense_fanout=true "
      "named_reader_link_evidence=true unrelated_document_traversal_skipped=true "
      "unowned_link_learning_event=true "
      "explicit_player_link_preserved=true fair_30_fetch_named_readers=true "
      "source_movie_page_identity_proven=true off_readers_not_repaired=true "
      "remote_js_executed=false live_media=false native_playback=false publication=false")
