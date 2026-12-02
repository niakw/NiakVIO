#!/usr/bin/env python3
"""Offline fail-closed same-SHA TMDB bootstrap differential."""
import importlib.util
import json
from pathlib import Path
src=Path(__file__).resolve().parents[1]/"scripts/classify_provider_metadata_dependency.py"
spec=importlib.util.spec_from_file_location("metadata_differential",src)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
SHA="a"*40
row={"schemaVersion":1,"sourceNiakvioSha":SHA,"provider":"demo","fixture":"film-2014",
"providerArtifactSha256":"b"*64,"workerOk":True,"streamCount":1,"proofAuthority":False,
"publicationAuthority":False,"nativePlaybackAuthority":False,"rawAddressRetained":False,
"headersRetained":False,"bodyRetained":False,
"rows":[{"streamSha256":"c"*64,"url":"https://private.example/x?secret=PRIVATE"}]}
a=mod.classify(row,{**row,"streamCount":0},source_sha=SHA,configured=True)
assert a["causalClass"]=="title_metadata_bootstrap_required"
assert a["withMetadataStreamCount"]==1 and a["withoutMetadataStreamCount"]==0
for secret in ("https://","private.example","PRIVATE","secret"):
    assert secret not in json.dumps(a)
assert mod.classify(row,{**row,"streamCount":2},source_sha=SHA,configured=True)[
    "causalClass"]=="bootstrap_not_required_for_this_positive"
assert mod.classify({**row,"streamCount":0},{**row,"streamCount":0},
                    source_sha=SHA,configured=True)["causalClass"]=="both_contexts_zero"
assert mod.classify(row,{**row,"streamCount":0},
                    source_sha=SHA,configured=False)["causalClass"]=="tmdb_bootstrap_unavailable_environment"
for bad in [
   ({**row,"providerArtifactSha256":"d"*64},{**row,"streamCount":0}),
   ({**row,"rawAddressRetained":True},{**row,"streamCount":0}),
   ({**row,"workerOk":False},{**row,"streamCount":0}),
   ({**row,"sourceNiakvioSha":"c"*40},{**row,"streamCount":0}),
   (row,{**row,"streamCount":None}),
]:
    try: mod.classify(*bad,source_sha=SHA,configured=True)
    except ValueError: pass
    else: raise AssertionError("fail-closed validation missing")
print("Official Node TMDB-bootstrap differential classification passed")
