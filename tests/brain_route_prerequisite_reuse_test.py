#!/usr/bin/env python3
"""FORCE route proof is reuseable only on unchanged provider bytes."""
from __future__ import annotations
import hashlib
import importlib.util
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "brain_route_prerequisite_reuse",
    ROOT/".github/scripts/brain_route_prerequisite_reuse.py",
)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    (root/"providers").mkdir()
    source=root/"providers/alpha.js"
    source.write_text("current-provider-bytes",encoding="utf-8")
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    row={
        "providerId":"alpha","status":"proven",
        "source":{"kind":"niakvio-native-current","path":"providers/alpha.js","sha256":digest},
        "executionRouteCount":1,
        "routeData":[{"status":200,"source":{"sha256":digest}}],
        "tasks":[{"workerStatus":"ok","serverSuccess":True,"providerRequestCount":2,"streamCount":0}],
    }
    assert mod.pending_route_refresh(["alpha","beta"],{"providers":[row]},root)==(["beta"],["alpha"])
    for field,value in (
        ("status","blocked"),("executionRouteCount",0),
        ("routeData",[]),("tasks",[]),
        ("source",{"kind":"niakvio-native-current","path":"providers/alpha.js","sha256":"0"*64}),
        ("source",{"kind":"niakvio-native-current","path":"../outside.js","sha256":digest}),
    ):
        changed={**row,field:value}
        assert mod.pending_route_refresh(["alpha"],{"providers":[changed]},root)==(["alpha"],[]),field
    for field,value in (
        ("routeData",[{"status":403,"source":{"sha256":digest}}]),
        ("tasks",[{"workerStatus":"ok","serverSuccess":False,"providerRequestCount":3}]),
    ):
        assert mod.pending_route_refresh(["alpha"],{"providers":[{**row,field:value}]},root)==(["alpha"],[]),field
    source.write_text("new-parent-bytes",encoding="utf-8")
    assert mod.pending_route_refresh(["alpha"],{"providers":[row]},root)==(["alpha"],[])
    assert mod.pending_route_refresh(["alpha"],{},root)==(["alpha"],[])

print("Brain exact-byte route prerequisite reuse / fail-closed test passed")
