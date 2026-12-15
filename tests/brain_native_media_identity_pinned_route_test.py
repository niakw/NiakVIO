#!/usr/bin/env python3
"""Read REAL archived NuvioTV Mugi bytes + media-join debt through pinned Brain.

Historical-only: Mugi's current published provider may have different bytes.
This verifies causal routing, not playback, title/episode identity or repair.
"""
from __future__ import annotations

import hashlib
import json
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
real=[row for row in ledger["rows"] if row.get("nativeRunId")=="49435518896"]
assert len(real)==1 and real[0]["provider"]=="mugiwarastream"
source=real[0]
assert source["sourceNiakvioSha"]=="17737ee6527d21baffa17e88e061c3e741173754"
assert source["providerArtifactSha256"]=="2e98ebf6a13ebb33dd7a300e9c9550c89aaa8e3c8d3fee1fba3869a14182872d"
archived=ROOT/"providers/mugiwarastream--nuvio--2e98ebf6a13ebb33.js"
assert hashlib.sha256(archived.read_bytes()).hexdigest()==source["providerArtifactSha256"]
manifest=json.loads((ROOT/"manifest.json").read_text(encoding="utf-8"))
published=[row for row in manifest["scrapers"] if row.get("id")=="mugiwarastream" and row.get("enabled") is True]
assert len(published)==1
# Different historical/current JS files are NEVER called the same execution.
is_current=(published[0]["filename"]=="providers/"+archived.name)
obs=_provider_android_tv_emulator_observations(
    ledger,"mugiwarastream",current_bundle_sha256=source["providerArtifactSha256"],
    active_manifest_scopes=["manifest.json"]
)
matched=[row for row in obs if row.get("sourceRunId")=="49435518896"]
assert len(matched)==1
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
      "native_run=49435518896 target_layer=harness mutations=false "
      "media_playback_retested=false certified_repairs=0")
