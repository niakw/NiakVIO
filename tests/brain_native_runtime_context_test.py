#!/usr/bin/env python3
"""Fail-closed Brain source-digest/native-connection context tests."""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from brain_oracles.native_runtime_context import selected

FLAGS = dict(proofAuthority=False, publicationAuthority=False,
             nativePlaybackAuthority=False, providerMutationAuthority=False)
with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    (root/"providers").mkdir()
    (root/"providers/demo.js").write_bytes(b"provider-source")
    digest = hashlib.sha256(b"provider-source").hexdigest()
    manifest = {"scrapers": [
        {"id":"demo","filename":"providers/demo.js","enabled":True},
    ]}
    memory = {"schemaVersion":1,
              "authority":"exact-source-node-metadata-versus-official-android-tv-diagnostic-only",
              "rows":[{
                  "provider":"demo","fixture":"film-2014",
                  "providerArtifactSha256":digest,"sourceNiakvioSha":"a"*40,
                  "nodeRunId":"46855167416","nativeRunId":"46806425064",
                  "nodeTmdbConfigured":True,
                  "nodeCausalClass":"title_metadata_bootstrap_required",
                  "nodeWithTmdbStreams":1,"nodeWithoutTmdbStreams":0,
                  "nativeTmdbConfigured":True,
                  "observedNativeFailureCategory":"connection_error",
                  "nativeSelected":True,"nativeReturnedZero":True,
                  "rawAddressRetained":False,"headersRetained":False,
                  "bodyRetained":False,**FLAGS
              }],**FLAGS}
    native = {"schemaVersion":1,"authority":"official-android-tv-emulator-diagnostic-only",
              "rows":[{
                  "provider":"demo","fixture":"film-2014",
                  "providerArtifactSha256":digest,
                  "nativeRunId":"46806425064","appSelected":True,
                  "nativeExtractionZeroObserved":True,
                  "nativeRuntimeUnattributedCategories":["connection_error"],**FLAGS
              }],**FLAGS}
    result = selected(root, manifest, native, memory)
    assert list(result) == ["demo"], result
    row = result["demo"]
    assert row["nodeTmdbDependencyProven"] is True
    assert row["nativeClientNetworkErrorObserved"] is True
    assert row["targetLayer"] == "client_runtime_or_network"
    assert row["providerMutationEligible"] is False
    assert row["nextExperiment"] == "same_host_request_native_okhttp_dns_tls_transport"
    assert all(row[field] is False for field in ("proofAuthority","nativePlaybackAuthority","publicationAuthority"))
    assert not any(key in json.dumps(row) for key in ["https://","token=","PRIVATE"])
    def mutation(m, n=native):
        assert selected(root,manifest,n,m)=={}
    mutation({**memory, "proofAuthority":True})
    mutation({**memory, "rows":[{**memory["rows"][0], "nodeWithTmdbStreams":0}]})
    mutation({**memory, "rows":[{**memory["rows"][0], "nodeTmdbConfigured":False}]})
    mutation({**memory, "rows":[{**memory["rows"][0], "providerArtifactSha256":"a"*64}]})
    mutation({**memory, "rows":[{**memory["rows"][0], "nativeRunId":"1111111111"}]})
    assert selected(root,manifest,{**native,"rows":[]},memory)=={}
    assert selected(root,manifest,{**native,"rows":[{**native["rows"][0],"appSelected":False}]},memory)=={}
    assert selected(root,manifest,{**native,"rows":[{**native["rows"][0],"nativeRuntimeUnattributedCategories":[]}]},memory)=={}
    assert selected(root,manifest,{**native,"rows":[{**native["rows"][0],"providerMutationAuthority":True}]},memory)=={}
    (root/"providers/demo.js").write_bytes(b"changed")
    assert selected(root,manifest,native,memory)=={}

# Real current Brain memory can be superseded, but if the materialized JS
# matches its source digest, its prior and official observed native zero must
# match. The test must never make this past diagnostic a playback certificate.
actual = json.loads((ROOT/"automation/brain-runtime-context-evidence.json").read_text())
ledger = json.loads((ROOT/"automation/brain-android-tv-emulator-history.json").read_text())
manifest = json.loads((ROOT/"manifest.json").read_text())
frontier = selected(ROOT,manifest,ledger,actual)
if frontier:
    assert frontier["purstream"]["targetLayer"]=="client_runtime_or_network"
    assert frontier["purstream"]["nativeErrorCategory"]=="connection_error"
# Learning must ACTUALLY short-circuit provider mutations, not merely
# display a non-authoritative causal frontier in a summary JSON.
from run_brain_learning_queue import defer_attested_native_network_context
import ast
queue = {
    "nativeRuntimeContextCausalFrontier": {"demo": row},
    "pendingProviders": ["demo", "sibling"],
    "completedInCycle": [],
    "clientRuntimeNetworkDeferredProviders": [],
    "clientRuntimeNetworkDeferredProviderCount": 0,
}
state = {"attemptCount": 0}
out = defer_attested_native_network_context(
    "demo", state, {"provider": "demo", "status": "NO PROOF"}, queue
)
assert out["attempts"] == [] and out["finalLab"] is None
assert out["providerMutationAttempted"] is False
assert out["blockedByClientOrNetwork"] is True
assert state["attemptCount"] == 0
assert state["lastStatus"] == "client_runtime_network_replay_required"
assert queue["pendingProviders"] == ["sibling"]
assert queue["clientRuntimeNetworkDeferredProviders"] == ["demo"]
assert queue["clientRuntimeNetworkDeferredProviderCount"] == 1
try:
    defer_attested_native_network_context("sibling", {}, {}, queue)
except ValueError:
    pass
else:
    raise AssertionError("unattested sibling must not inherit deferral")
learning_source = (ROOT / "scripts/run_brain_learning_queue.py").read_text(encoding="utf-8")
ast.parse(learning_source)
assert 'if provider_id in queue["nativeRuntimeContextCausalFrontier"]:' in learning_source
assert 'defer_attested_native_network_context(provider_id, state, info, queue)' in learning_source
assert '"clientRuntimeNetworkDeferredProviderCount": queue["clientRuntimeNetworkDeferredProviderCount"]' in learning_source
print("Brain official TV + Node metadata context causality gate passed; mutation defer executable")
