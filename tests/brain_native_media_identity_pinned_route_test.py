#!/usr/bin/env python3
"""Read retained exact NuvioTV Mugi bytes + media-join debt through pinned Brain.

The ten-observation per-provider memory is bounded: choose the latest retained
positive source, verify its own immutable JS, never revive an evicted run as if
it were current, and never turn a historical observation into native proof.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path
from niakvio_brain_llm.contracts import RepairRequest
from niakvio_brain_llm.niakvio_adapter import _provider_android_tv_emulator_observations
from niakvio_brain_llm.routing import route_request
from importlib.util import module_from_spec, spec_from_file_location

ROOT=Path(__file__).resolve().parents[1]
pin=json.loads((ROOT/"automation/brain-pinned-source.json").read_text(encoding="utf-8"))
gitlink=subprocess.check_output(
    ["git","ls-tree","HEAD","--","brain-llm"],cwd=ROOT,text=True,
).strip()
assert gitlink=="160000 commit "+pin["sha"]+"\tbrain-llm",gitlink
assert pin["brainCiConclusion"]=="success" and pin["brainSecurityConclusion"]=="success"
ledger=json.loads((ROOT/"automation/brain-android-tv-emulator-history.json").read_text(encoding="utf-8"))
# Use newest source-pinned positive identity debt still in bounded memory.
# Every selected row is checked against its own retained immutable provider JS.
real=[row for row in ledger["rows"]
      if row.get("provider")=="mugiwarastream"
      and row.get("requestType")=="anime"
      and row.get("nativeExtractionPositiveObserved") is True
      and row.get("nativeExtractionReturnedCount")==2
      and "ready" in (row.get("playerStates") or [])
      and any(t.get("blockedStage")=="node_native_stream_hash_unmatched"
              and t.get("nextEvidenceTool")=="node_url_rotation_vs_native_final_media"
              and t.get("publicationAuthority") is False
              and t.get("providerJsMutationAllowed") is False
              for t in (row.get("nativeProofDebtTasks") or []))]
assert real,"Bounded Brain memory dropped all actual Mugi READY identity-gap witnesses"
real.sort(key=lambda row:int(row["nativeRunId"]),reverse=True)
source=real[0]
assert re.fullmatch(r"[0-9a-f]{40}",source["sourceNiakvioSha"])
assert re.fullmatch(r"[0-9a-f]{64}",source["providerArtifactSha256"])
digest=source["providerArtifactSha256"]
archived=ROOT/("tests/fixtures/archived-providers/mugiwarastream--nuvio--"+digest[:16]+".js")
assert archived.is_file() and archived.resolve().is_relative_to((ROOT/"tests/fixtures").resolve())
assert hashlib.sha256(archived.read_bytes()).hexdigest()==digest
projection_manifests=[
    (ROOT/"manifest.json",json.loads((ROOT/"manifest.json").read_text(encoding="utf-8"))),
    (ROOT/"vf"/"manifest.json",json.loads((ROOT/"vf"/"manifest.json").read_text(encoding="utf-8"))),
]
published=[]
for manifest_path,manifest in projection_manifests:
    for row in manifest["scrapers"]:
        if row.get("id")=="mugiwarastream" and row.get("enabled") is True:
            published.append((manifest_path,row))
assert len(published)==1
manifest_path,published_entry=published[0]
published_path=(manifest_path.parent/published_entry["filename"]).resolve()
assert published_path.is_relative_to((ROOT/"providers").resolve())
# Different historical/current JS files are NEVER called the same execution.
is_current=(published_path==archived)
obs=_provider_android_tv_emulator_observations(
    ledger,"mugiwarastream",current_bundle_sha256=digest,
    active_manifest_scopes=["manifest.json"]
)
matched=[row for row in obs if row.get("sourceRunId")==source["nativeRunId"]]
assert len(matched)==1,"Exact current-archive Mugi source not retained by Brain adapter"
row=matched[0]
assert row["nativeTvMediaIdentityJoinGap"] is True
assert row["nativeExtractionReturnedCount"]==2
assert row["playerStates"]==["ready"]
for flag in ("proofAuthority","publicationAuthority","nativePlaybackAuthority","providerMutationAuthority"):
    assert row[flag] is False
request=RepairRequest(
    provider_id="mugiwarastream",status="REGRESSION PROVIDER",
    failure_class="media_extraction_gap",advisor_only=True,
    observations=[{"source":"official-android-tv-emulator","value":row}],
)
decision=route_request(request)
assert decision.mode=="probe" and decision.target_layer=="harness",decision
assert decision.strategy=="verify_node_url_rotation_vs_native_final_media",decision
assert decision.allowed_mutations==[] and decision.requires_llm is False
for bad in (
    {**row,"nativeTvMediaIdentityJoinGap":False},
    {**row,"sourceNiakvioSha":"not-current-source"},
    {**row,"providerArtifactSha256":"stale-provider-bytes"},
    {**row,"sourceRunId":"other"},
    {**row,"appSelected":False},
    {**row,"nativeExtractionPositiveObserved":False},
    {**row,"playerStates":["error"]},
    {**row,"providerMutationAuthority":True},
):
    request.observations=[{"source":"official-android-tv-emulator","value":bad}]
    assert route_request(request).strategy!="verify_node_url_rotation_vs_native_final_media"
sourcefile=ROOT/"brain-llm/scripts/route_android_tv_emulator_feedback.py"
spec=spec_from_file_location("real_mugi_feedback",sourcefile)
assert spec and spec.loader
mod=module_from_spec(spec);spec.loader.exec_module(mod)
assert mod._diagnostic_signature(source)=="anime:reader_ready_media_identity_join_pending"
for forbidden in ("https://","token=","cookie=","Authorization","private.example"):
    assert forbidden not in json.dumps(row)
print("BRAIN_NATIVE_MEDIA_JOIN_REAL_SOURCE_PIN_OK provider=mugiwarastream "
      "historical_js_exact=true currently_published="+str(is_current).lower()+" "
      "native_run="+source["nativeRunId"]+" target_layer=harness mutations=false "
      "media_playback_retested=false certified_repairs=0")
