#!/usr/bin/env python3
"""Real archived Purstream NuvioTV UI-subtitle gap must stay non-mutating."""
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
assert gitlink=="160000 commit "+pin["sha"]+"\tbrain-llm"
manifest=json.loads((ROOT/"manifest.json").read_text(encoding="utf-8"))
providers=[p for p in manifest["scrapers"]
           if p.get("id")=="purstream" and p.get("enabled") is True]
assert len(providers)==1
published=ROOT/providers[0]["filename"]
assert published.resolve().is_relative_to((ROOT/"providers").resolve())
# Exact historical version, retained within the provider-version policy.
archived=ROOT/"providers/purstream--nuvio--4c294ec8e0bc9c82.js"
assert archived.is_file() and archived.resolve().is_relative_to((ROOT/"providers").resolve())
digest=hashlib.sha256(archived.read_bytes()).hexdigest()
assert digest=="4c294ec8e0bc9c8273a14481bc39b1e1921ecc38e73ed71e542e9233e02e2e5b"
is_current=published==archived
ledger=json.loads((ROOT/"automation/brain-android-tv-emulator-history.json").read_text(encoding="utf-8"))
obs=_provider_android_tv_emulator_observations(
    ledger,"purstream",current_bundle_sha256=digest,active_manifest_scopes=["manifest.json"]
)
# Durable Brain history retains one representative per causal family rather
# than every consecutive replay of the same archived provider JS. The newer
# #49507665467 is exact archived byte-identical to #49493273856 and has the
# same Media3 4-text-formats/zero-Compose-source UI gap. Its source SHA stays
# checked against the actual sanitized ledger below.
native_runs={"49489006950","49493273856","49507665467"}
matched=[row for row in obs if row.get("sourceRunId") in native_runs
         and row.get("nativeTvSubtitleUiObserverGap") is True]
assert matched,"Brain dropped the source-pinned archived subtitle UI causal family"
row=matched[0]
original=next(x for x in ledger["rows"] if x.get("nativeRunId")==row["sourceRunId"])
assert original["sourceNiakvioSha"]==row["sourceNiakvioSha"]
assert original["providerArtifactSha256"]==digest
assert row["nativeTvAudioUiObserverGap"] is False
assert row["nativeExtractionPositiveObserved"] is True
assert row["playerStates"]==["ready"]
assert row["readerEvidenceComplete"] is False
assert all(row[k] is False for k in (
    "proofAuthority","publicationAuthority","nativePlaybackAuthority","providerMutationAuthority"
))
request=RepairRequest(
    provider_id="purstream",status="FULL OK",failure_class="healthy",
    advisor_only=True,observations=[{"source":"official-android-tv-emulator","value":row}],
)
decision=route_request(request)
assert decision.mode=="probe" and decision.target_layer=="harness",decision
assert decision.strategy=="verify_official_tv_subtitle_language_card_vs_attached_media3",decision
assert decision.allowed_mutations==[] and decision.requires_llm is False
for forbidden in ("https://","token=","cookie=","Authorization","private.example"):
    assert forbidden not in json.dumps(row)
for broken in (
    {**row,"nativeTvSubtitleUiObserverGap":False},
    {**row,"sourceNiakvioSha":"not-source-pinned"},
    {**row,"providerArtifactSha256":"not-exact"},
    {**row,"nativeExtractionPositiveObserved":False},
    {**row,"appSelected":False},
    {**row,"playerStates":[]},
    {**row,"providerMutationAuthority":True},
):
    request.observations=[{"source":"official-android-tv-emulator","value":broken}]
    failed=route_request(request)
    assert failed.strategy!="verify_official_tv_subtitle_language_card_vs_attached_media3",broken
print("BRAIN_NATIVE_SUBTITLE_UI_REAL_SOURCE_PIN_OK provider=purstream "+
      "archived_js_exact=true current_published="+str(is_current).lower()+" media3_text_supported=4 ui_sources=0 "+
      "target_layer=harness provider_mutation=false native_certified=0")
