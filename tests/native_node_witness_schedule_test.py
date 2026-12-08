#!/usr/bin/env python3
"""Negative and positive same-source Node witness scheduling tests."""
from __future__ import annotations
import copy
import hashlib
import json
import sys
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import native_node_witness_schedule as mod
from rotating_corpus import fixture_by_slug
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    (root/"providers").mkdir()
    src=root/"providers"/"demo.js"
    src.write_bytes(b"synthetic immutable provider bytes")
    manifest={"scrapers":[{"id":"DEMO","enabled":True,"supportedTypes":["anime"],
                           "canonicalSupportedTypes":["anime"],"filename":"providers/demo.js"}]}
    man=root/"manifest.json"
    man.write_text(json.dumps(manifest),encoding="utf-8")
    a="high-school-of-the-dead-2010-s01e01"
    b="black-clover-2017-s01e01"
    f=fixture_by_slug(a)
    row={"provider":"demo","fixtureSlug":a,"tmdbId":str(f["tmdbId"]),
         "season":1,"episode":1,"lane":"anime",
         "providerArtifactSha256":hashlib.sha256(src.read_bytes()).hexdigest(),
         "nodeEnrichedStreams":2,"nodeMinimalStreams":1,
         "syntheticTmdbFallbackCount":0,"identityContradictions":0,
         "identityStatus":"unknown","selectedSettingsProfile":"empty"}
    ledger={"schemaVersion":1,"sourceRunId":"48065719541",
            "sourceNiakvioSha":"a"*40,"authority":"node-fixture-scheduling-only",
            "proofAuthority":False,"publicationAuthority":False,
            "nativePlaybackAuthority":False,"witnesses":[row]}
    for existing in ([a],[b]):
        fixtures,positives=mod.schedule(manifest,"demo",man,ledger,existing,[a,b],root=root)
        assert fixtures==[a,b] and positives==[a],(fixtures,positives)
    for field,value in [
      ("providerArtifactSha256","0"*64),("tmdbId","0"),
      ("season",2),("episode",2),("nodeMinimalStreams",True),
      ("nodeMinimalStreams",0),("nodeEnrichedStreams",0),
      ("syntheticTmdbFallbackCount",1),("syntheticTmdbFallbackCount",False),("identityContradictions",1),("identityContradictions",False),
      ("identityStatus","contradiction"),("selectedSettingsProfile","changed"),
      ("fixtureSlug","unknown")]:
        broken=copy.deepcopy(ledger)
        broken["witnesses"][0][field]=value
        assert mod.witnesses(manifest,"demo",man,broken,root=root)==[],field
    for field in ("proofAuthority","publicationAuthority","nativePlaybackAuthority"):
        broken=copy.deepcopy(ledger)
        broken[field]=True
        assert mod.witnesses(manifest,"demo",man,broken,root=root)==[],field
    broken=copy.deepcopy(ledger)
    broken["sourceNiakvioSha"]="invalid"
    assert mod.witnesses(manifest,"demo",man,broken,root=root)==[]
    off=copy.deepcopy(manifest)
    off["scrapers"][0]["enabled"]=False
    assert mod.witnesses(off,"demo",man,ledger,root=root)==[]
print("FIELD_NATIVE_NODE_WITNESS_SCHEDULE scope=synthetic old_missing=true same_work=true baseline_preserved=true proof=false repairs=0")
