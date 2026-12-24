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
projection_manifests = [
    (ROOT / "manifest.json", json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))),
    (ROOT / "vf" / "manifest.json", json.loads((ROOT / "vf" / "manifest.json").read_text(encoding="utf-8"))),
]
ledger=json.loads((ROOT/"automation/native-node-source-witnesses.json").read_text(encoding="utf-8"))
expected={
 "french-manga":"health-anime-95479-s1e1",
 "neko-sama":"high-school-of-the-dead-2010-s01e01",
 "kurage":"black-clover-2017-s01e01",
 "purstream":"health-movie-157336",
}
assert len(ledger["witnesses"])==len(expected)
assert set(item["provider"] for item in ledger["witnesses"])==set(expected)
current_count = 0
superseded_count = 0
for row in ledger["witnesses"]:
    provider=row["provider"]
    matched=[]
    for candidate_path, candidate_manifest in projection_manifests:
        for item in candidate_manifest["scrapers"]:
            if str(item.get("id","")).casefold().replace("_","-")==provider:
                matched.append((candidate_path, candidate_manifest, item))
    assert len(matched)==1 and matched[0][2].get("enabled") is True
    manifest_path, manifest, manifest_row = matched[0]
    filename=manifest_row["filename"]
    actual_path=(manifest_path.parent/filename).resolve()
    providers_root=(ROOT/"providers").resolve()
    assert actual_path.is_relative_to(providers_root) and actual_path.is_file()
    actual=hashlib.sha256(actual_path.read_bytes()).hexdigest()
    selected=witnesses(manifest,provider,manifest_path,ledger,root=ROOT)
    if actual==row["providerArtifactSha256"]:
        # Only exact current bytes retain Node scheduling eligibility.
        assert selected==[expected[provider]],(provider,selected)
        current_count+=1
    else:
        # Keep the older positive in historical memory, but do not claim it
        # validates newly published code. The scheduler must fail closed.
        assert selected==[],(provider,"stale Node witness scheduled",selected)
        superseded_count+=1
    stale=copy.deepcopy(ledger)
    stale["witnesses"]=[{**entry, "providerArtifactSha256":"0"*64}
                         if entry["provider"]==provider else entry
                         for entry in stale["witnesses"]]
    assert witnesses(manifest,provider,manifest_path,stale,root=ROOT)==[]
assert current_count + superseded_count == len(expected)
print(
    f"FIELD_NATIVE_REAL_NODE_WITNESSES archived={len(expected)} "
    f"current_published_byte_witnesses={current_count} "
    f"superseded_witnesses={superseded_count} "
    "stale_rejected=true canonical_fixtures=true native_decoded=false "
    "identity_verified=false production_repairs=0"
)
