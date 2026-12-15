#!/usr/bin/env python3
"""Use real exact published Purstream bytes + archived TV Media3 to test pinned Brain.

This test proves the routing boundary (harness over provider), NOT new native
playback, correct episode, selectable tracks or a provider repair.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess

from niakvio_brain_llm.contracts import RepairRequest
from niakvio_brain_llm.niakvio_adapter import _provider_android_tv_emulator_observations
from niakvio_brain_llm.routing import route_request

ROOT=Path(__file__).resolve().parents[1]
pin=json.loads((ROOT/"automation/brain-pinned-source.json").read_text(encoding="utf-8"))
gitlink=subprocess.check_output(
    ["git","ls-tree","HEAD","--","brain-llm"],cwd=ROOT,text=True,
).strip()
assert gitlink == "160000 commit "+pin["sha"]+"\tbrain-llm"
manifest=json.loads((ROOT/"manifest.json").read_text(encoding="utf-8"))
entries=[e for e in manifest["scrapers"] if e.get("id")=="purstream" and e.get("enabled") is True]
assert len(entries)==1
file=ROOT/entries[0]["filename"]
assert file.resolve().is_relative_to((ROOT/"providers").resolve())
digest=hashlib.sha256(file.read_bytes()).hexdigest()
ledger=json.loads((ROOT/"automation/brain-android-tv-emulator-history.json").read_text(encoding="utf-8"))
observations=_provider_android_tv_emulator_observations(
    ledger,"purstream",current_bundle_sha256=digest,active_manifest_scopes=["manifest.json"]
)
matched=[row for row in observations if row.get("sourceRunId")=="49430900590"]
assert len(matched)==1, "expected source-pinned official Purstream TV witness"
row=matched[0]
assert row["nativeTvAudioUiObserverGap"] is True, "upstream Brain lost attached Media3/UI causal fact"
assert row["nativeExtractionPositiveObserved"] is True and "ready" in row["playerStates"]
assert row["readerEvidenceComplete"] is False
assert all(row[k] is False for k in (
    "proofAuthority","publicationAuthority","nativePlaybackAuthority","providerMutationAuthority"
))
request=RepairRequest(
    provider_id="purstream",status="NO PROOF",failure_class="media_extraction_gap",
    advisor_only=True,observations=[{"source":"official-android-tv-emulator","value":row}],
)
decision=route_request(request)
assert decision.mode=="probe" and decision.target_layer=="harness",decision
assert decision.strategy=="verify_official_tv_audio_overlay_vs_attached_media3"
assert decision.allowed_mutations==[] and decision.requires_llm is False
for forbidden in ("https://","token=","cookie=","Authorization","private.example"):
    assert forbidden not in json.dumps(row)
for broken in (
    {**row,"nativeTvAudioUiObserverGap":False},
    {**row,"sourceNiakvioSha":"not-source-pinned"},
    {**row,"providerArtifactSha256":"not-exact"},
    {**row,"nativeExtractionPositiveObserved":False},
    {**row,"appSelected":False},
    {**row,"playerStates":[]},
    {**row,"providerMutationAuthority":True},
):
    request.observations=[{"source":"official-android-tv-emulator","value":broken}]
    failed=route_request(request)
    assert failed.strategy!="verify_official_tv_audio_overlay_vs_attached_media3",broken
print(
    "BRAIN_NATIVE_MEDIA3_REAL_SOURCE_PIN_OK provider=purstream "
    "exact_published_sha=true archived_media3_audio_supported=2 ui_audio=0 "
    "target_layer=harness provider_mutation=false model_executed=false "
    "native_playback_retested=false certified_repairs=0"
)
