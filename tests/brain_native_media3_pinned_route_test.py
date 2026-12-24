#!/usr/bin/env python3
"""Use retained exact historical Purstream bytes + archived TV Media3 to test pinned Brain.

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
projection_manifests=[
    (ROOT/"manifest.json",json.loads((ROOT/"manifest.json").read_text(encoding="utf-8"))),
    (ROOT/"vf"/"manifest.json",json.loads((ROOT/"vf"/"manifest.json").read_text(encoding="utf-8"))),
]
entries=[]
for manifest_path,manifest in projection_manifests:
    for entry in manifest["scrapers"]:
        if entry.get("id")=="purstream" and entry.get("enabled") is True:
            entries.append((manifest_path,entry))
assert len(entries)==1
# The native audio/UI gap belongs to an older *retained* JS release.
# It must not be passed off as evidence for the current manifest's bytes.
manifest_path,published_entry=entries[0]
published=(manifest_path.parent/published_entry["filename"]).resolve()
assert published.is_relative_to((ROOT/"providers").resolve())
archived=ROOT/"tests/fixtures/archived-providers/purstream--nuvio--4c294ec8e0bc9c82.js"
assert archived.is_file() and archived.resolve().is_relative_to((ROOT/"tests/fixtures").resolve())
digest=hashlib.sha256(archived.read_bytes()).hexdigest()
assert digest=="4c294ec8e0bc9c8273a14481bc39b1e1921ecc38e73ed71e542e9233e02e2e5b"
is_current=published==archived
ledger=json.loads((ROOT/"automation/brain-android-tv-emulator-history.json").read_text(encoding="utf-8"))
observations=_provider_android_tv_emulator_observations(
    ledger,"purstream",current_bundle_sha256=digest,active_manifest_scopes=["manifest.json"]
)
# Brain retains one representative per causal signature within four slots.
# The historical audio observer debt remains a source-pinned oracle even after
# newer, genuinely improved Purstream UI runs; never pin a single old run ID.
old_audio_runs={"49483091874","49447486947","49430900590"}
matched=[row for row in observations if row.get("sourceRunId") in old_audio_runs
         and row.get("nativeTvAudioUiObserverGap") is True]
assert matched, "Brain dropped the source-pinned historical audio UI causal family"
row=matched[0]
original=next(x for x in ledger["rows"]
              if x.get("nativeRunId")==row["sourceRunId"])
assert original["providerArtifactSha256"]==digest
assert original["sourceNiakvioSha"]==row["sourceNiakvioSha"]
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
    "exact_archived_sha=true current_published="+str(is_current).lower()+" archived_media3_audio_supported=2 ui_audio=0 "
    "target_layer=harness provider_mutation=false model_executed=false "
    "native_playback_retested=false certified_repairs=0"
)
