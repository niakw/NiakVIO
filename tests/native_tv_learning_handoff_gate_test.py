#!/usr/bin/env python3
"""Exercise the actual TV->Learning selector on exact bytes and negative controls."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "native_tv_learning_gate", ROOT / "scripts/select_native_brain_learning_handoff.py")
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    (root / "providers").mkdir()
    (root / "vf").mkdir()
    code = b"// source-owned JS bytes: no stream keys or URLs\n"
    digest = hashlib.sha256(code).hexdigest()
    filename = "providers/neko-sama--nuvio--" + digest[:16] + ".js"
    (root / filename).write_bytes(code)
    (root / "manifest.json").write_text(json.dumps({
        "scrapers": [{"id": "neko-sama", "enabled": True, "filename": filename}]
    }))
    (root / "vf/manifest.json").write_text(json.dumps({
        "scrapers": [{"id": "neko-sama", "enabled": True,
                      "filename": "../" + filename}]
    }))
    source = "a" * 40
    run = "49430900590"
    fixture = "black-clover-2017-s01e01"
    row = {
        "provider": "neko-sama", "fixture": fixture, "sourceNiakvioSha": source,
        "nativeRunId": run, "manifestScope": "manifest.json",
        "appSelected": True, "readerEvidenceComplete": True,
        "nativeExtractionZeroObserved": True,
        "nativeExtractionPositiveObserved": False, "providerArtifactSha256": digest,
        **{key: False for key in module.DENIED},
    }
    decision = {
        "provider": "neko-sama", "fixture": fixture, "mode": "llm_repair",
        "targetLayer": "provider", "strategy": "fresh_owned_player_extractor",
        "diagnosticSignature": "anime:extraction_zero",
        "nextStep": "source_pinned_brain_causal_diagnosis",
        "modelExecuted": False, **{key: False for key in module.DENIED},
    }
    route = {
        "schemaVersion": 1, "authority": "android-tv-brain-route-plan-only",
        "sourceNiakvioSha": source, "nativeRunId": run, "primaryClient": "tv",
        "routes": [decision], "modelExecuted": False,
        **{key: False for key in module.DENIED},
    }
    history = {
        "schemaVersion": 1, "authority": "official-android-tv-emulator-diagnostic-only",
        "primaryClient": "tv", "rows": [row],
        **{key: False for key in module.DENIED},
    }
    census = {"repairQueue": ["neko-sama"], "lifecycleDisabledQueue": [],
              "providers": [{"provider": "neko-sama", "status": "REGRESSION PROVIDER"}]}
    dispatched = {"schemaVersion": 2, "providers": {}}
    def choose(r=route, h=history, c=census, d=dispatched):
        return module.select(root, r, h, c, d)
    good = choose()
    assert good["eligible"] and good["modelExecuted"] is False
    assert good["sourceNiakvioSha"] == source and good["nativeRunId"] == run
    assert len(good["dispatchFingerprint"]) == 64
    assert good["dispatchFingerprint"] == choose()["dispatchFingerprint"]

    prior = {"schemaVersion": 2, "providers": {"neko-sama": {
        "dispatchedFingerprints": [good["dispatchFingerprint"]]}}}
    assert not choose(d=prior)["eligible"]
    assert choose(d=prior)["reason"] == "previously_dispatched_fingerprint"

    def edited(data, **updates):
        return {**data, **updates}
    assert not choose(r=edited(route, sourceNiakvioSha="b" * 40))["eligible"]
    assert not choose(h=edited(history, rows=[edited(row, nativeRunId="11111111")]))["eligible"]
    assert not choose(h=edited(history, rows=[row, row]))["eligible"]
    assert not choose(h=edited(history, rows=[edited(row, providerArtifactSha256="b" * 64)]))["eligible"]
    assert not choose(h=edited(history, rows=[edited(row, nativeExtractionPositiveObserved=True)]))["eligible"]
    assert not choose(r=edited(route, routes=[edited(decision, targetLayer="harness")]))["eligible"]
    assert not choose(r=edited(route, routes=[edited(decision, mode="llm_diagnose")]))["eligible"]
    assert not choose(r=edited(route, routes=[edited(decision, candidateExperiment={"candidateOnly": True})]))["eligible"]
    assert not choose(c=edited(census, repairQueue=["anime-sama"]))["eligible"]
    assert not choose(c=edited(census, lifecycleDisabledQueue=["neko-sama"]))["eligible"]
    assert not choose(r=edited(route, routes=[edited(decision, modelExecuted=True)]))["eligible"]
    assert not choose(r=edited(route, routes=[edited(decision, publicationAuthority=True)]))["eligible"]
    for bad in (edited(route, nativePlaybackAuthority=True),
                edited(route, sourceNiakvioSha="../../../../etc/passwd")):
        try:
            choose(r=bad)
        except ValueError:
            pass
        else:
            raise AssertionError("untrusted route must fail closed")
    (root / filename).write_bytes(code + b"// provider changed\n")
    assert not choose()["eligible"], "stale proof cannot authorize current-byte Learning"

# The old Android TV feedback must route non-authoritatively before dispatch.
workflow = (ROOT / ".github/workflows/brain-android-tv-emulator-feedback.yml").read_text()
assert workflow.index("Route the exact TV replay through Brain as diagnosis only") < workflow.index(
    "Persist non-authoritative Brain TV diagnostic memory on main")

# Real #49451320266 exposed a shell failure: jq -e on a valid false boolean
# returned exit 1 before the ineligible branch could exit successfully.
assert "eligible=\"$(jq -r '.eligible' \"$RUNNER_TEMP/brain-tv-learning-handoff.json\")\"" in workflow
assert "eligible=\"$(jq -er '.eligible' \"$RUNNER_TEMP/brain-tv-learning-handoff.json\")\"" not in workflow
assert workflow.index("Dispatch source-pinned provider Learning only on verified current bytes") > workflow.index(
    "Persist non-authoritative Brain TV diagnostic memory on main")
assert "FIELD_BRAIN_NATIVE_TV_LEARNING_DISPATCH skipped=not_current_eligible_repair" in workflow
print("NATIVE_TV_LEARNING_HANDOFF_GATE_OK positive=true stale_bytes_rejected=true "
      "harness_rejected=true prior_fingerprint_rejected=true model_executed=false")
