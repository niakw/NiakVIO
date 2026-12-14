#!/usr/bin/env python3
"""Source-pinned Brain selection and executable clean anime JSON Lego on real JS."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts/provider_patches"))
from select_proven_anime_json_family_candidate_v1 import apply_candidate  # noqa: E402
import neko_sama_runtime_v1 as anime  # noqa: E402

SHA = "7f1a137d48c756687f477211c3e29d78a83e4ee40df2fc6066f252ebf4e0f535"
SITE = "https://neko-sama.fr"
LEGO = "scripts/provider_patches/neko_sama_runtime_v1.py"
SOURCE = "https://raw.githubusercontent.com/Gowaru/gowaru-nuvio-providers/main/providers/neko-sama.js"


def row(route: str, **kwargs: object) -> dict:
    value = {
        "route": route,
        "origin": SITE,
        "role": "detail",
        "method": "GET",
        "semanticType": "anime",
        "fixture": "jujutsu-kaisen-s01e01",
        "requestSpecReusable": True,
        "providerValueCorrelation": route == "/anime/{slug}",
        "proofModelVersion": 5,
        "status": 200,
        "taskStreamCount": 4,
        "taskRawStreamCount": 4,
        "source": {"kind": "upstream-current", "sourceId": "gowaru", "sha256": SHA, "url": SOURCE},
    }
    value.update(kwargs)
    return value


def trial(rows: list[dict], lkg: dict | None = None) -> tuple[bool, list, dict]:
    overrides = {"provider_patches": {"neko-sama": {
        "official_site": "https://animes-sama.su",
        "provider_lego_scripts": [LEGO],
        "provider_lego_options": {LEGO: {"base": "https://animes-sama.su"}},
    }}}
    merged = {"providers": [{"providerId": "neko-sama", "routeData": rows}]}
    changed, selected = apply_candidate(overrides, merged, {"neko-sama"}, lkg=lkg)
    return changed, selected, overrides


positives = [row("/fr/data/search.json"), row("/anime/{slug}")]
changed, selected, updated = trial(positives)
assert changed and len(selected) == 1, (changed, selected)
assert selected[0]["family"] == "catalogue-json-anime-seasons-v1"
assert selected[0]["proofRoutes"] == ["/anime/{slug}", "/fr/data/search.json"]
assert selected[0]["nativePlaybackCertified"] is False
option = updated["provider_patches"]["neko-sama"]["provider_lego_options"][LEGO]
assert option["mode"] == "catalogue_json_seasons_v1" and option["base"] == SITE
again, same = apply_candidate(
    updated, {"providers": [{"providerId": "neko-sama", "routeData": positives}]}, {"neko-sama"},
)
assert again is False and len(same) == 1
bad_pairs = [
    [positives[0]],
    [positives[1]],
    [positives[0], row("/anime/{slug}", taskStreamCount=0)],
    [positives[0], row("/anime/{slug}", providerValueCorrelation=False)],
    [positives[0], row("/anime/{slug}", origin="https://attacker.invalid")],
    [positives[0], row("/anime/{slug}", status=404)],
    [positives[0], row("/anime/{slug}", source={**positives[1]["source"], "sha256": "b" * 64})],
    [positives[0], row("/anime/{slug}", fixture="another-anime-s01e01")],
    [positives[0], row("/anime/fixture-literal")],
    [positives[0], row("/anime/{slug}", source={**positives[1]["source"], "kind": "candidate"})],
    [positives[0], row("/anime/{slug}", source={**positives[1]["source"], "url": SOURCE.replace("neko-sama.js", "unrelated.js")})],
    [row("/fr/data/search.json", origin="https://127.0.0.1"), positives[1]],
]
for bad in bad_pairs:
    altered, chosen, _ = trial(bad)
    assert not altered and not chosen, bad

# A Fast Repair wave may rediscover only the legacy WP family while a
# different, source-pinned current JSON family is retained in durable LKG.
# The historical proof can seed an *isolated candidate*, never acceptance.
lkg = {"providers": {"neko-sama": {
    "source": positives[0]["source"],
    "routeData": positives,
}}}
legacy_wp = [{"route": "/wp-content/themes/animestream-child/player/",
              "origin": "https://animes-sama.su", "status": 200}]
changed, replayed, recovered = trial(legacy_wp, lkg=lkg)
assert changed and len(replayed) == 1, (changed, replayed)
assert replayed[0]["sourceEvidence"] == "persisted-exact-source-route-proof-lkg"
assert replayed[0]["liveRevalidationRequired"] is True
assert replayed[0]["freshPlaybackEvidence"] is False
assert replayed[0]["candidateOnlyPrior"] is True
assert recovered["provider_patches"]["neko-sama"]["provider_lego_options"][LEGO]["base"] == SITE

# Fresh/current JSON-route evidence (including a negative) must supersede
# LKG. A tampered root source cannot masquerade as two pinned route proofs.
assert trial([row("/fr/data/search.json", taskStreamCount=0)], lkg=lkg)[1] == []
bad_lkg = json.loads(json.dumps(lkg))
bad_lkg["providers"]["neko-sama"]["source"]["sha256"] = "b" * 64
assert trial(legacy_wp, lkg=bad_lkg)[1] == []
assert trial(legacy_wp, lkg={"providers": {}})[1] == []

# Exercise the exact persisted evidence available to subsequent real waves.
durable_lkg = json.loads((ROOT / "automation/provider-route-proof-lkg.json").read_text(encoding="utf-8"))
_, durable_selected, _ = trial(legacy_wp, lkg=durable_lkg)
assert len(durable_selected) == 1, "Neko source-pinned durable JSON prior not selected"
assert durable_selected[0]["sourceFixture"] == "jujutsu-kaisen-s01e01"
assert durable_selected[0]["nativePlaybackCertified"] is False

cfg = {
    "mode": "catalogue_json_seasons_v1",
    "base": SITE,
    "provider": "neko-sama",
    "name": "Neko-Sama",
    "userAgent": "Mozilla/5.0 NiakVIO-test",
}
js = anime._neko_wrapper().replace("MARKER_PLACEHOLDER", anime.MARKER).replace(
    "CONFIG_PLACEHOLDER", json.dumps(cfg, separators=(",", ":"))
)
assert "NIAKVIO_CATALOGUE_JSON_SEASONS_SOURCE_FAMILY_V1" in js
assert 'c.mode==="catalogue_json_seasons_v1"' in js
baseline = js.replace('"mode":"catalogue_json_seasons_v1"', '"mode":"neko_wp"', 1)
runner = r"""
const fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(process.argv[2],'utf8');
const mode=process.argv[3],calls=[],playerCalls=[],coreCalls=[];
// NuvioTV's Java URL parser returns empty path for a bare HTTPS origin;
// WHATWG Node URL returns '/'. Mirror only that verified native difference.
class NativeRootURL extends URL {
  get pathname(){ const p=super.pathname; return mode.startsWith('native-url-')&&p==='/'?'':p; }
}
const catalog=mode==='wrong-title'?[{name:'One Piece',slug:'one-piece'}]:
 [{name:'Jujutsu Kaisen',slug:'jujutsu-kaisen'}];
function episodes(name,number,part=''){
 return {name:'Saison '+name+part,episods:{vostfr:[{
  num:number,players:[{src:mode==='private-host'?'https://localhost/player':'https://player.test/ep'+number}]
 }]}};
}
const seasons=[episodes(mode==='wrong-season'?2:1,mode==='wrong-episode'?2:1)];
if(mode==='duplicate-part')seasons.push(episodes(1,1,' partie 2'));
const content='<html><h1>Jujutsu Kaisen</h1><script id="js-seasons-data" type="application/json">'+
 JSON.stringify(seasons)+'</script></html>';
const sandbox={
 module:{exports:{getStreams:async()=>[]}},exports:{},
 URL:mode.startsWith('native-url-')?NativeRootURL:URL,URLSearchParams,Date,Promise,console,Buffer,atob:(x)=>Buffer.from(x,'base64').toString('utf8'),
 __nuvioMediaContext:mode.startsWith('native-')?undefined:
  {tmdbMetadata:{title:'Jujutsu Kaisen'},mediaType:'anime'},
 __nuvioCoreGetTmdbDataV1:mode==='native-no-core'?undefined:async(request)=>{
  coreCalls.push(request);
  if(mode==='native-core-throws')throw new Error('test Core unavailable');
  return {
    state:'ok',
    tmdbId:mode==='native-wrong-id'?'123456':request.tmdbId,
    tmdbNamespace:mode==='native-wrong-namespace'?'movie':request.tmdbNamespace,
    metadata:mode==='native-missing-title'?{}:{name:'Jujutsu Kaisen'}
  };
 },
 fetch:async(url,opt={})=>{
  url=String(url);calls.push(url);
  const u=new URL(url);
  let body='',status=200,type='application/json';
  if(u.origin==='https://neko-sama.fr'&&u.pathname==='/fr/data/search.json'){
    body=JSON.stringify(catalog);
  } else if(u.origin==='https://neko-sama.fr'&&u.pathname==='/anime/jujutsu-kaisen'){
    body=content;type='text/html';
  } else {status=404;}
  return {ok:status===200,status,url:u.pathname==='/anime/jujutsu-kaisen'
     ?(mode==='cross-origin'?'https://evil.test/details':
       mode==='moved-host'?'https://neko-sama-fr.com/anime/jujutsu-kaisen':
       mode==='moved-private'?'https://127.0.0.1/anime/jujutsu-kaisen':
       mode==='moved-query'?'https://neko-sama-fr.com/anime/jujutsu-kaisen?q=evil':
       mode==='moved-credentials'?'https://user:pass@neko-sama-fr.com/anime/jujutsu-kaisen':
       mode==='moved-wrong-slug'?'https://neko-sama-fr.com/anime/other-anime':url):url,
   headers:{get:()=>type},text:async()=>body,json:async()=>JSON.parse(body)};
 },
 _crawlDirectMedia:async(player,ref)=>{
  playerCalls.push(player[0]);
  return [{url:'https://cdn.test/S01E01/master.m3u8',name:'Neko',headers:{Referer:ref}}];
 }
};
sandbox.globalThis=sandbox;
vm.runInNewContext(source,sandbox,{timeout:5000});
(async()=>{
 const id=mode==='native-invalid-id'?'untrusted':'95479';
 const type=mode==='native-movie'?'movie':'anime';
 const episode=mode==='native-wrong-episode'?2:1;
 const rows=await sandbox.module.exports.getStreams(id,type,1,episode);
 process.stdout.write(JSON.stringify({rows,calls:calls.map(x=>new URL(x).pathname),playerCalls,coreCalls}));
})().catch(err=>{console.error(err.stack||err);process.exit(1)});
"""
with tempfile.TemporaryDirectory(prefix="neko-json-brain-family-") as directory:
    d = Path(directory)
    source = d / "current.cjs"
    old = d / "old.cjs"
    probe = d / "probe.cjs"
    source.write_text(js, encoding="utf-8")
    old.write_text(baseline, encoding="utf-8")
    probe.write_text(runner, encoding="utf-8")
    subprocess.run(["node", "--check", str(source)], check=True, cwd=ROOT, timeout=15)

    def replay(path: Path, mode: str) -> dict:
        proc = subprocess.run(
            ["node", str(probe), str(path), mode], cwd=ROOT,
            capture_output=True, text=True, timeout=20,
        )
        assert proc.returncode == 0, (mode, proc.stdout, proc.stderr)
        return json.loads(proc.stdout)

    before = replay(old, "positive")
    assert before["rows"] == [] and not before["playerCalls"], before
    result = replay(source, "positive")
    assert len(result["rows"]) == 1, result
    assert result["coreCalls"] == [], result
    # Actual NuvioTV ABI does not provide Node's __nuvioMediaContext.
    # Core must supply authenticated TMDB aliases without changing the
    # source-owned episode/identity gates or creating a synthetic title.
    native = replay(source, "native-positional")
    assert len(native["rows"]) == 1, native
    assert native["calls"] == ["/fr/data/search.json", "/anime/jujutsu-kaisen"], native
    assert len(native["coreCalls"]) == 1, native
    assert native["coreCalls"][0] == {
        "tmdbId": "95479", "mediaType": "anime", "tmdbNamespace": "tv",
        "season": 1, "episode": 1,
    }, native
    assert native["rows"][0]["niakvioIdentityAuthority"] == "provider-source-coordinate-v1"
    # The official QuickJS URL polyfill uses java.net.URL.path: a bare
    # hostname has pathname="" (not "/" as in Node). The old strict root
    # check stopped before the first source JSON request.
    old_root = js.replace(
        'if((root.pathname!==""&&root.pathname!=="/")||root.search||root.hash)return []',
        'if(root.pathname!=="/"||root.search||root.hash)return []', 1,
    )
    assert old_root != js
    old_root_path = d / "native_root_old.cjs"
    old_root_path.write_text(old_root, encoding="utf-8")
    prior_native_url = replay(old_root_path, "native-url-positional")
    assert not prior_native_url["rows"] and not prior_native_url["calls"], prior_native_url
    current_native_url = replay(source, "native-url-positional")
    assert len(current_native_url["rows"]) == 1, current_native_url
    assert current_native_url["calls"] == ["/fr/data/search.json", "/anime/jujutsu-kaisen"], current_native_url
    assert len(current_native_url["coreCalls"]) == 1, current_native_url
    # Accept only the two representations of origin root: not a non-root
    # pathname, which would change the source authority being queried.
    nonroot = js.replace('"base":"https://neko-sama.fr"', '"base":"https://neko-sama.fr/fr"', 1)
    assert nonroot != js
    nonroot_path = d / "native_nonroot.cjs"
    nonroot_path.write_text(nonroot, encoding="utf-8")
    reject_nonroot = replay(nonroot_path, "native-url-positional")
    assert not reject_nonroot["rows"] and not reject_nonroot["calls"], reject_nonroot
    for native_case in ("native-no-core", "native-core-throws",
                        "native-wrong-id", "native-wrong-namespace",
                        "native-missing-title", "native-invalid-id",
                        "native-wrong-episode", "native-movie"):
        case = replay(source, native_case)
        assert not case["rows"], (native_case, case)
        assert not case["playerCalls"], (native_case, case)
    stream = result["rows"][0]
    assert stream["url"] == "https://cdn.test/S01E01/master.m3u8"
    assert stream["niakvioIdentityAuthority"] == "provider-source-coordinate-v1"
    assert stream["niakvioIdentitySourceTitle"] == "Jujutsu Kaisen"
    assert stream["niakvioIdentitySeason"] == stream["niakvioIdentityEpisode"] == 1
    assert stream["niakvioIdentityMediaType"] == "anime"
    assert result["calls"] == ["/fr/data/search.json", "/anime/jujutsu-kaisen"], result
    for mode in ("wrong-title", "wrong-season", "wrong-episode", "duplicate-part",
                 "private-host", "cross-origin", "moved-private", "moved-query",
                 "moved-credentials", "moved-wrong-slug"):
        negative = replay(source, mode)
        assert not negative["rows"], (mode, negative)
        assert not negative["playerCalls"], (mode, negative)
    moved = replay(source, "moved-host")
    assert len(moved["rows"]) == 1, moved
    assert moved["rows"][0]["headers"]["Referer"] == "https://neko-sama-fr.com/anime/jujutsu-kaisen", moved
    old_guard = 'if(finalUrl.origin!==expectedOrigin\n      && !catalogueJsonSamePathRedirect(url,finalUrl,expectedOrigin,kind,allowRelocated))return null;'
    legacy = js.replace(old_guard, "if(finalUrl.origin!==expectedOrigin)return null;", 1)
    assert legacy != js
    old_redirect = d / "old_redirect.cjs"
    old_redirect.write_text(legacy, encoding="utf-8")
    assert replay(old_redirect, "moved-host")["rows"] == []
    print("Neko JSON candidate: exact source S01E01, redirect old=0 new=1 with moved referer, native blank-root baseline=0 fixed=1 and non-root denied, 12 selector + 10 runtime negatives; not native playback")
