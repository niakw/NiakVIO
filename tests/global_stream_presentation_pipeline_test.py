#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from apply_provider_overrides import (  # noqa: E402
    apply_overrides,
    GLOBAL_MEDIA_TYPE_RESOLUTION,
    GLOBAL_STREAM_PRESENTATION,
    GLOBAL_STREAM_SCORE,
    GLOBAL_TELEMETRY,
)


def clean_v3_fixture(source: str) -> str:
    if "/* BEGIN NIAKVIO_PROVIDER */" in source:
        assert "NIAKVIO_PROVIDER_BASE_OWNED_V3" in source
        return source
    return (
        "/* BEGIN NIAKVIO_PROVIDER */\n"
        "/* NIAKVIO_PROVIDER_BASE_OWNED_V3 */\n"
        + source.rstrip()
        + "\n/* END NIAKVIO_PROVIDER */\n"
    )


def apply(provider: str, source: str) -> tuple[str, list[dict]]:
    source = clean_v3_fixture(source)
    payload, records = apply_overrides(provider, source.encode("utf-8"), phase="discovery")
    return payload.decode("utf-8"), records


# Facts and presentation are Core-wide layers, never provider-specific adapters.
for provider in ("purstream", "movix", "cineby", "animepahe", "goated"):
    source = "module.exports={getStreams:async()=>[{name:'X 4K VFF HEVC E-AC3 5.1 WEB-DL',url:'https://media.example/a.m3u8'}]};\n"
    output, records = apply(provider, source)
    assert "NUVIO_GLOBAL_STREAM_FACTS_V1" in output, provider
    assert "NUVIO_GLOBAL_STREAM_IDENTITY_V1" in output, provider
    assert "NUVIO_GLOBAL_STREAM_PRESENTATION_V1" in output, provider
    assert "NUVIO_GLOBAL_PROVIDER_BRANDING_V1" in output, provider
    assert "NUVIO_GLOBAL_STREAM_SCORE_V1" in output, provider
    assert "NUVIO_GLOBAL_TELEMETRY_V1" in output, provider
    assert "NUVIO_STREAM_OUTPUT_NETWORK_EVIDENCE_V10" in output, provider
    assert "NUVIO_STREAM_OUTPUT_HLS_MASTER_PREFERENCE_V11" in output, provider
    assert "NUVIO_STREAM_OUTPUT_MULTI_AUDIO_FRONTIER_V12" in output, provider
    assert "/* STARTFIX:CORE.STREAM_SANITIZER.V6 */" in output, provider
    assert output.index("NUVIO_GLOBAL_STREAM_FACTS_V1") < output.index("/* STARTFIX:CORE.STREAM_SANITIZER.V6 */"), provider
    assert output.index("/* STARTFIX:CORE.STREAM_SANITIZER.V6 */") < output.index("NUVIO_GLOBAL_STREAM_IDENTITY_V1"), provider
    assert output.index("NUVIO_GLOBAL_STREAM_IDENTITY_V1") < output.index("NUVIO_GLOBAL_MEDIA_TYPE_RESOLUTION_V1"), provider
    assert output.index("NUVIO_GLOBAL_MEDIA_TYPE_RESOLUTION_V1") < output.index("NUVIO_GLOBAL_STREAM_PRESENTATION_V1"), provider
    assert output.index("NUVIO_GLOBAL_STREAM_PRESENTATION_V1") < output.index("NUVIO_GLOBAL_RUNTIME_MEDIA_SAFETY_V1"), provider
    assert output.index("NUVIO_GLOBAL_RUNTIME_MEDIA_SAFETY_V1") < output.index("NUVIO_GLOBAL_PROVIDER_BRANDING_V1"), provider
    assert output.index("NUVIO_GLOBAL_PROVIDER_BRANDING_V1") < output.index("NUVIO_GLOBAL_STREAM_SCORE_V1"), provider
    assert output.index("NUVIO_GLOBAL_STREAM_SCORE_V1") < output.index("NUVIO_GLOBAL_TELEMETRY_V1"), provider
    assert any(
        row.get("path") == GLOBAL_MEDIA_TYPE_RESOLUTION
        and row.get("scope") == "global_media_type_resolution"
        for row in records
    ), (provider, records)
    assert any(
        row.get("path") == GLOBAL_STREAM_PRESENTATION
        and row.get("scope") == "global_stream_presentation"
        for row in records
    ), (provider, records)
    assert any(
        row.get("path") == GLOBAL_STREAM_SCORE
        and row.get("scope") == "global_stream_score"
        for row in records
    ), (provider, records)
    assert any(
        row.get("path") == GLOBAL_TELEMETRY
        and row.get("scope") == "global_telemetry"
        for row in records
    ), (provider, records)


# Native scalar contract: presentation is output-only and must run after deferred
# positive-result TMDB verification. This reproduces the official 4-argument
# getStreams(tmdbId, mediaType, season, episode) clients. TMDB credentials are
# runtime-only; tests must inject them explicitly and must never rely on an
# embedded repository credential.
native_source, _ = apply(
    "generic-core-test",
    "module.exports={getStreams:async()=>[{name:'Source 1080p WEB-DL HEVC E-AC3 5.1',url:'https://media.example/master.m3u8',quality:'1080p'}]};\n",
)
with tempfile.TemporaryDirectory(prefix="niakvio-presentation-order-") as raw:
    root = Path(raw)
    provider = root / "provider.cjs"
    runner = root / "runner.cjs"
    provider.write_text(native_source, encoding="utf-8")
    runner.write_text(
        """
global.TMDB_API_KEY='0123456789abcdef0123456789abcdef';
global.__native_fetch=function(){};
let tmdbCalls=0;
let mediaCalls=0;
global.fetch=async function(url){
  url=String(url);
  if(url.includes('api.themoviedb.org/3/movie/157336')){
    tmdbCalls++;
    return {
      ok:true,status:200,url:url,
      headers:{get:function(){return 'application/json';}},
      json:async()=>({
        id:157336,title:'Interstellar',release_date:'2014-11-05',runtime:169,
        genres:[{id:18,name:'Drama'}],original_language:'en',production_countries:[{iso_3166_1:'US'}],
        keywords:{keywords:[]},release_dates:{results:[{iso_3166_1:'FR',release_dates:[{certification:'-12'}]}]}
      }),
      text:async()=>''
    };
  }
  if(url.includes('media.example/master.m3u8')){
    mediaCalls++;
    return {
      ok:true,status:200,url:url,
      headers:{get:function(){return 'application/vnd.apple.mpegurl';}},
      text:async()=> '#EXTM3U\\n#EXT-X-TARGETDURATION:120\\n#EXTINF:120,\\nhttps://media.example/seg.ts\\n#EXT-X-ENDLIST'
    };
  }
  throw new Error('unexpected fetch '+url);
};
const p=require(""" + json.dumps(str(provider)) + """);
p.getStreams('157336','movie',undefined,undefined).then(function(rows){
  const row=rows[0]||{};
  console.log(JSON.stringify({row:row,tmdbCalls:tmdbCalls,mediaCalls:mediaCalls}));
}).catch(function(error){console.error(error&&error.stack||error);process.exit(1);});
""",
        encoding="utf-8",
    )
    completed = subprocess.run(
        ["node", str(runner)],
        text=True,
        encoding="utf-8",
        capture_output=True,
        timeout=20,
        check=False,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    native = json.loads(completed.stdout.strip())
    assert native["tmdbCalls"] == 1, native
    # V23 keeps the title uniform: provider + strongest proven quality only.
    # Language remains in the structured fields, badges and description.
    assert native["row"]["title"] == "Generic Core Test - 1080p", native
    assert not native["row"].get("language"), native
    assert "🌐 VO" not in native["row"]["description"], native
    assert native["row"]["name"] == native["row"]["title"], native
    assert native["row"]["duration"] == 169, native
    assert "Interstellar • 2014" in native["row"]["description"], native
    assert "⏱ 2h49" in native["row"]["description"], native
    assert "🔞 FR 12+" in native["row"]["description"], native
    assert native["row"]["size"] == native["row"]["description"], native
    assert {"1080p-full-hd", "webdl", "hevc", "dolby-digital-plus", "5.1"}.issubset(
        set(native["row"]["badgeIds"])
    ), native

# Terminal identity must validate the media recovered by the sanitizer, not the
# opaque player page returned by the provider. Same player endpoint, two requested
# episodes: S01E01 must reject terminal S03E01; S03E01 may retain it.
terminal_source, _ = apply(
    "purstream",
    "module.exports={getStreams:async()=>[{name:'Reader',url:'https://player.example/embed/opaque',headers:{Referer:'https://provider.example/title'}}]};\n",
)
with tempfile.TemporaryDirectory(prefix="niakvio-terminal-identity-") as raw:
    root = Path(raw)
    provider = root / "provider.cjs"
    runner = root / "runner.cjs"
    provider.write_text(terminal_source, encoding="utf-8")
    runner.write_text(
        """
global.fetch=async function(url){
  url=String(url);
  if(url.includes('player.example/embed/opaque')){
    const html='<video><source src="https://cdn.example/show/S03E01/master.m3u8"></video>';
    return {ok:true,status:200,url:url,headers:{get:k=>'text/html'},text:async()=>html};
  }
  if(url.includes('cdn.example/show/S03E01/master.m3u8')){
    const hls='#EXTM3U\\n#EXT-X-TARGETDURATION:120\\n#EXTINF:120,\\nseg.ts\\n#EXT-X-ENDLIST\\n';
    return {ok:true,status:200,url:url,headers:{get:k=>'application/vnd.apple.mpegurl'},text:async()=>hls,
      body:{getReader:()=>{let used=false;return {read:async()=>{if(used)return {done:true};used=true;return {done:false,value:new Uint8Array(Buffer.from(hls))}},cancel:async()=>{}}}}};
  }
  if(url.includes('api.themoviedb.org')) return {ok:false,status:404,url:url,headers:{get:()=> 'application/json'},json:async()=>({}),text:async()=>''};
  throw new Error('unexpected fetch '+url);
};
const p=require(""" + json.dumps(str(provider)) + """);
Promise.all([
  p.getStreams('46296','tv',1,1),
  p.getStreams('46296','tv',3,1)
]).then(function(rows){
  console.log(JSON.stringify({wrong:rows[0],matching:rows[1]}));
}).catch(function(error){console.error(error&&error.stack||error);process.exit(1);});
""",
        encoding="utf-8",
    )
    completed = subprocess.run(
        ["node", str(runner)],
        text=True,
        encoding="utf-8",
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    terminal_identity = json.loads(completed.stdout.strip())
    assert terminal_identity["wrong"] == [], terminal_identity
    assert terminal_identity["matching"], terminal_identity
    assert terminal_identity["matching"][0]["url"] == "https://cdn.example/show/S03E01/master.m3u8", terminal_identity

# Reapplication is idempotent: global Core wrappers are replaced/reused, never stacked.
first, _ = apply("cineby", "module.exports={getStreams:async()=>[]};\n")
second, _ = apply("cineby", first)
assert second.count("NUVIO_GLOBAL_STREAM_FACTS_V1") == 1
assert second.count("NUVIO_GLOBAL_STREAM_IDENTITY_V1") == 1
assert second.count("NUVIO_GLOBAL_MEDIA_TYPE_RESOLUTION_V1") == 1
assert second.count("NUVIO_GLOBAL_STREAM_PRESENTATION_V1") == 1
assert second.count("NUVIO_GLOBAL_STREAM_SCORE_V1") == 1
assert second.count("NUVIO_GLOBAL_TELEMETRY_V1") == 1

apply_source = (ROOT / "scripts/apply_provider_overrides.py").read_text(encoding="utf-8")
presentation_source = (ROOT / "scripts/provider_patches/global_stream_presentation_v1.py").read_text(encoding="utf-8")
assert "GLOBAL_STREAM_PRESENTATION" in apply_source
assert '"scope": "global_stream_presentation"' in apply_source
assert "FACTS_PATH" in presentation_source
assert "global_stream_facts_v1.py" in presentation_source
assert "purstream_stream_facts_v1.py" not in presentation_source
assert not (ROOT / "scripts/provider_patches/purstream_stream_facts_v1.py").exists()

# Explicitly keep the established icon/UI contract while rejecting placeholder
# provider/media labels and filling missing media facts through shared Core TMDB.
fallback = subprocess.run(
    [sys.executable, str(ROOT / "tests" / "global_stream_presentation_metadata_fallback_test.py")],
    text=True,
    encoding="utf-8",
    capture_output=True,
    timeout=30,
    check=False,
)
assert fallback.returncode == 0, fallback.stdout + fallback.stderr

print("global stream facts/presentation/branding/sanitizer order and client projection tests passed")
