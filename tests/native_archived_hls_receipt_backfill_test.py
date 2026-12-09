#!/usr/bin/env python3
"""Exact-native artifact HLS receipt old-report backfill (diagnostic-only).

No network requests, no emulator launch, no media identity or publication proof.
The real Neko-Sama/Purstream receipt shape is replayed with negative witnesses.
"""
from __future__ import annotations

import base64
import copy
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "native_historical_receipt",
    ROOT / "scripts/augment_sanitized_native_reader_receipt.py",
)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)

provider = "neko-sama"
fixture = "high-school-of-the-dead-2010-s01e01"
encoded = base64.urlsafe_b64encode(provider.encode()).decode().rstrip("=")
scope = dict(client="tv", provider=provider, fixture=fixture, requestType="anime")
brain = {
    "schemaVersion": 5,
    "evidenceComplete": False,
    "observations": [{
        **scope, "observationLayer": "player", "routeMode": "declared",
        "index": 0, "state": "ready", "failureStage": "none",
        "playerVideoFormatObserved": True, "independentTransportConflict": False,
        "failureClass": "healthy",
    }],
    "nativeIdentityJoinDiagnostics": [{
        **scope, "complete": False,
        "blockingStage": "stream_identity_unverified",
        "nodeSourceIdentityConflicts": 0, "diagnosticOnly": True,
        "publicationAuthority": False, "providerJsMutationAllowed": False,
        "rawAddressRetained": False,
    }],
    "policy": {
        "publicationAllowed": False, "productionWritesAllowed": False,
    },
}
prefix = "I/NiakvioCorpus( 8033): "
player = (
    "FIELD_NATIVE_PLAYER client=tv fixture=" + fixture
    + " provider64=" + encoded
    + " request_type=anime route_mode=declared index=0 state=ready"
    + " engine=nuvio-tv-production production_surface=true"
    + " diagnostic_played=true failure_stage=none"
    + " video_width=1280 video_height=720"
)
transport = (
    "FIELD_NATIVE_TRANSPORT client=tv fixture=" + fixture
    + " provider64=" + encoded
    + " request_type=anime route_mode=declared index=0"
    + " state=ok kind=hls status=200 extm3u=true"
    + " hls_root_kind=multivariant hls_child_kind=media"
    + " hls_chain_reason=media_playlist_child"
)
log = prefix + player + "\n" + prefix + transport + "\n"

assert mod.augment(brain, log) == 1
assert brain["observations"][0]["nativeMediaTransportKind"] == "hls_media_child"
assert mod.augment(brain, log) == 0
assert brain["nativeIdentityJoinDiagnostics"][0]["complete"] is False
assert brain["policy"]["publicationAllowed"] is False

def no_progress(text=log, change=None):
    data = copy.deepcopy(brain)
    data["observations"][0].pop("nativeMediaTransportKind", None)
    if change:
        change(data)
    assert mod.augment(data, text) == 0, (text[:90], data)
    assert "nativeMediaTransportKind" not in data["observations"][0]

mutations = [
    log.replace("state=ok kind=hls", "state=error kind=hls"),
    log.replace("status=200", "status=403"),
    log.replace("extm3u=true", "extm3u=false"),
    log.replace("hls_child_kind=media", "hls_child_kind=multivariant"),
    log.replace("media_playlist_child", "child_unexpected_multivariant"),
    log.replace("diagnostic_played=true", "diagnostic_played=false"),
    log.replace("production_surface=true", "production_surface=false"),
    log.replace("video_width=1280", "video_width=0"),
    log.replace("provider64=" + encoded, "provider64=YmFkLXByb3ZpZGVy"),
    log.replace("route_mode=declared", "route_mode=capability_probe"),
    log.replace("index=0", "index=1"),
    log.replace("I/NiakvioCorpus(", "I/PluginRuntime("),
    log + prefix + transport + "\n",
    log + prefix + player + "\n",
]
for text in mutations:
    no_progress(text)
for field,value in [
    ("state", "timeout"),
    ("failureStage", "player"),
    ("playerVideoFormatObserved", False),
    ("independentTransportConflict", True),
    ("provider", "kurage"),
    ("index", 1),
]:
    no_progress(change=lambda data, f=field, v=value:
                data["observations"][0].__setitem__(f,v))
for field,value in [
    ("complete", True),
    ("blockingStage", "conflicting_evidence"),
    ("nodeSourceIdentityConflicts", 1),
    ("diagnosticOnly", False),
    ("publicationAuthority", True),
    ("providerJsMutationAllowed", True),
    ("rawAddressRetained", True),
]:
    no_progress(change=lambda data, f=field, v=value:
                data["nativeIdentityJoinDiagnostics"][0].__setitem__(f,v))
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    report = root / f"tv-native-corpus-{fixture}-brain.json"
    native = root / f"tv-native-corpus-{fixture}.log"
    initial = copy.deepcopy(brain)
    initial["observations"][0].pop("nativeMediaTransportKind")
    report.write_text(json.dumps(initial), encoding="utf-8")
    native.write_text(log + "EXTERNAL SECRET_URL=https://not.persisted.invalid?token=SECRET\n",
                      encoding="utf-8")
    assert mod.process(root) == (1,1)
    assert mod.process(root) == (0,0)
    persisted = report.read_text(encoding="utf-8")
    assert "nativeMediaTransportKind" in persisted
    assert "not.persisted.invalid" not in persisted and "SECRET" not in persisted

workflow = (ROOT / ".github/workflows/brain-android-tv-emulator-feedback.yml").read_text()
assert "augment_sanitized_native_reader_receipt.py" in workflow
assert workflow.index("augment_sanitized_native_reader_receipt.py") < workflow.index(
    "python3 scripts/ingest_brain_android_tv_emulator.py")
print("FIELD_NATIVE_ARCHIVED_HLS_RECEIPT_BACKFILL same_work=true "
      "old_diagnostic_corrected=true marker_tamper_rejected=27 "
      "no_media_replays=true playback_certifications=0 provider_repairs=0")
