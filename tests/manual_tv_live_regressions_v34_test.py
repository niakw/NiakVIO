#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "provider_patches"))

subprocess.run([sys.executable, "scripts/upgrade_mugiwara_episode_failclosed_v2.py"], cwd=ROOT, check=True)
provider_base_before_v34 = (ROOT / "scripts/provider_base_store.py").read_bytes()
subprocess.run([sys.executable, "scripts/upgrade_manual_tv_live_regressions_v34.py"], cwd=ROOT, check=True)
provider_base_after_first = (ROOT / "scripts/provider_base_store.py").read_bytes()
assert provider_base_after_first == provider_base_before_v34, (
    "committed ProviderBase must already be at the canonical V34 fixed point; "
    "the validation test may not repair repository bytes"
)
subprocess.run([sys.executable, "scripts/upgrade_manual_tv_live_regressions_v34.py"], cwd=ROOT, check=True)
assert (ROOT / "scripts/provider_base_store.py").read_bytes() == provider_base_after_first, (
    "V34 ProviderBase migration must be byte-idempotent on reapplication"
)


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


presentation = load(ROOT / "scripts/provider_patches/global_stream_presentation_v1.py", "presentation_v34")
sanitizer = load(ROOT / "scripts/provider_patches/stream_output_sanitizer_v8.py", "sanitizer_v8")

base = r'''
"use strict";
async function getStreams() {
  return [
    {name:"Example 1080P Hindi",title:"Example 1080P Hindi",quality:"720p",language:"VO",url:"https://good.example/video.mp4"},
    {name:"Example dead",title:"Example dead",quality:"480p",language:"VO",url:"https://dead.example/video.mp4"}
  ];
}
module.exports={getStreams};
'''

patched = presentation.apply(base, context={"provider_id": "moviebox"})
options = {
    "probe_all_urls": True,
    "probe_direct_media": True,
    "max_probes": 8,
    "probe_timeout_ms": 1200,
    "min_vod_duration_seconds": 60,
}
once = sanitizer.apply(patched, options=options, context={"provider_id": "moviebox"})
twice = sanitizer.apply(once, options=options, context={"provider_id": "moviebox"})
assert once == twice, "V8 is not byte-idempotent on identical reapplication"

runner = r'''
function headers(type){return{get:(key)=>String(key).toLowerCase()==="content-type"?type:""}}
global.fetch=async(url)=>{
  const u=String(url);
  if(u.includes("dead.example")) throw new Error("network dead");
  if(u.includes("good.example")){
    const bytes=new Uint8Array([0,0,0,24,102,116,121,112,105,115,111,109]);
    return{ok:true,status:200,url:u,headers:headers("video/mp4"),arrayBuffer:async()=>bytes.buffer};
  }
  throw new Error("unexpected fetch "+u);
};
const provider=require(process.argv[2]);
(async()=>{
  const rows=await provider.getStreams("157336","movie");
  if(rows.length!==1)throw new Error("strict V8 did not drop dead row: "+JSON.stringify(rows));
  const row=rows[0];
  if(row.quality!=="720p")throw new Error("explicit quality evidence lost: "+JSON.stringify(row));
  // Core V25+ uses canonical language codes in structured fields and the
  // localized human-readable name in presentation. Preserve both; VO is not
  // sufficient evidence for a specific language on its own.
  if(row.language!=="hi"||row.presentationFacts?.language!=="hi")throw new Error("canonical Hindi evidence lost: "+JSON.stringify(row));
  if(!row.description.includes("Hindi")||!row.badgeIds.includes("lang-hi")||!row.displayBadges.includes("HI")||row.badgeIds.includes("vo"))throw new Error("detailed Hindi display evidence lost: "+JSON.stringify(row));
  if(row.sourceLanguage!=="VO"||!String(row.sourceTitle||"").includes("Hindi"))throw new Error("raw language provenance lost: "+JSON.stringify(row));
  if(!/720p/i.test(String(row.title||"")))throw new Error("normalized title missing explicit quality: "+JSON.stringify(row));
  console.log("MANUAL_TV_V34_RUNTIME_OK rows=1 quality="+row.quality+" language="+row.language);
})().catch(e=>{console.error(e);process.exit(1)});
'''

with tempfile.TemporaryDirectory() as tmp:
    tmp_path = Path(tmp)
    provider = tmp_path / "provider.js"
    test = tmp_path / "test.js"
    provider.write_text(once, encoding="utf-8")
    test.write_text(runner, encoding="utf-8")
    subprocess.run(["node", str(test), str(provider)], check=True, timeout=20)

presentation_source = (ROOT / "scripts/provider_patches/global_stream_presentation_v1.py").read_text(encoding="utf-8")
provider_base = (ROOT / "scripts/provider_base_store.py").read_text(encoding="utf-8")
compositor = (ROOT / "scripts/apply_provider_overrides.py").read_text(encoding="utf-8")
mugiwara = (ROOT / "scripts/provider_patches/mugiwarastream_packed_runtime_v1.py").read_text(encoding="utf-8")
revision = __import__("re").search(r'REVISION\s*=\s*"[^"]*-v(\d+)"', presentation_source)
assert revision and int(revision.group(1)) >= 22, revision.group(0) if revision else None
assert 'function qualityFromHeightP(h)' in presentation_source
assert 'if(meaningful(r&&r.quality))' in presentation_source
assert '["hindi","hi"]' in presentation_source
assert provider_base.count("NIAKVIO_PROVIDER_ROUTE_MEDIA_COMPAT_V34") == 1
assert provider_base.count("function _spv34RouteMediaCompatible(route, mediaType) {") == 1
assert "_spv34RouteMediaCompatible(route, mediaType)" in provider_base
route_helper = provider_base.split("function _spv34RouteMediaCompatible(route, mediaType) {", 1)[1].split("function _learnedUrls", 1)[0]
assert 'if (actual === "series") actual = "tv";' in route_helper
assert 'actual === "series" || actual === "anime"' not in route_helper
selection = __import__("re").search(
    r'GLOBAL_STREAM_SANITIZER = "scripts/provider_patches/stream_output_sanitizer_v(\d+)\.py"',
    compositor,
)
assert selection and int(selection.group(1)) >= 8, selection.group(0) if selection else None
assert f"NUVIO_STREAM_SANITIZER_V{selection.group(1)}_SELECTION" in compositor
assert "NUVIO_STREAM_OUTPUT_STRICT_PROBE_V8" in compositor
assert "NIAKVIO_MUGIWARA_EPISODE_FAIL_CLOSED_V2" in mugiwara
assert 'if(q.type!=="movie")return[]' in mugiwara
print(f"manual TV live regressions V34 sanitizer-floor contract passed current=v{selection.group(1)}")
