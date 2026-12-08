#!/usr/bin/env python3
"""Real published-provider byte authority for the four Node-positive TV witnesses.

No network, no native decode, no new media URLs, no production mutation.
"""
from __future__ import annotations
import copy
import hashlib
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from native_node_witness_schedule import witnesses
manifest_path=ROOT/"manifest.json"
manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
ledger=json.loads((ROOT/"automation/native-node-source-witnesses.json").read_text(encoding="utf-8"))
expected={
 "french-manga":"health-anime-95479-s1e1",
 "neko-sama":"high-school-of-the-dead-2010-s01e01",
 "kurage":"black-clover-2017-s01e01",
 "purstream":"health-movie-157336",
}
assert len(ledger["witnesses"])==len(expected)
assert set(item["provider"] for item in ledger["witnesses"])==set(expected)
for row in ledger["witnesses"]:
    provider=row["provider"]
    matched=[item for item in manifest["scrapers"] if
             str(item.get("id","")).casefold().replace("_","-")==provider]
    assert len(matched)==1 and matched[0].get("enabled") is True
    filename=matched[0]["filename"]
    assert filename.startswith("providers/") and ".." not in filename
    actual=hashlib.sha256((ROOT/filename).read_bytes()).hexdigest()
    assert actual==row["providerArtifactSha256"],(provider,"witness stale")
    selected=witnesses(manifest,provider,manifest_path,ledger,root=ROOT)
    assert selected==[expected[provider]],(provider,selected)
    stale=copy.deepcopy(ledger)
    stale["witnesses"]=[{**entry, "providerArtifactSha256":"0"*64}
                         if entry["provider"]==provider else entry
                         for entry in stale["witnesses"]]
    assert witnesses(manifest,provider,manifest_path,stale,root=ROOT)==[]
print("FIELD_NATIVE_REAL_NODE_WITNESSES providers=4 current_published_bytes=true stale_rejected=true canonical_fixtures=true native_decoded=false identity_verified=false production_repairs=0")
