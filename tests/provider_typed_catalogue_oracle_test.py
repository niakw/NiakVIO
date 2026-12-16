#!/usr/bin/env python3
"""Bounded read-only typed TMDB-route oracle contract and negative controls."""
from __future__ import annotations
import importlib.util
import sys
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
spec=importlib.util.spec_from_file_location("typed_catalogue_oracle",ROOT/"scripts/probe_typed_catalogue_oracle.py")
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

cfg=mod.load(ROOT/".github/triggers/provider-typed-catalogue-oracle.json")
hubs=mod.load(ROOT/"provider-hubs.json")["providers"]
plan=mod.select_targets(cfg,hubs,mod.active_ids())
assert len(plan)==4
assert {row[0] for row in plan}=={"shuttletv","skstream"}
assert {row[2]["lane"] for row in plan}=={"movie","tv"}
assert any(row[2]["slug"]=="house-of-the-dragon-2022-s01e01" and row[2]["tmdbId"]=="94997" for row in plan)
assert all(str(row[1]).startswith("https://") for row in plan)
bad={**cfg,"targets":[{"provider":"native-hub46","fixtureSlugs":["interstellar"]}]}
try:
    mod.select_targets(bad,hubs,mod.active_ids())
except ValueError:
    pass
else:
    raise AssertionError("disabled/excluded provider admitted")
wrong={**cfg,"publicationAllowed":True}
assert wrong["publicationAllowed"] is True

movie=next(row[2] for row in plan if row[2]["slug"]=="interstellar")
positive=b"<html><h1>Interstellar</h1></html>"
with patch.object(mod,"network_probe",return_value=(
    "http_2xx",positive,"text/html","https://shuttletv.gd/movie/157336"
)):
    actual=mod.probe_one("shuttletv","https://shuttletv.gd/",movie)
assert actual["sourceOwnedDetailAttested"] is True and actual["candidateRoute"]=="/movie/{tmdbId}"
assert not actual["terminalMediaVerified"] and not actual["nativePlaybackVerified"]
assert not actual["providerMutationAllowed"] and not actual["publicationAuthority"]
assert actual["diagnostic"]["documentClass"]=="exact_source_heading"
assert actual["diagnostic"]["canonicalPathRetained"] is True
with patch.object(mod,"network_probe",return_value=(
    "http_2xx",positive,"text/html","https://attacker.example/movie/157336"
)):
    wrong=mod.probe_one("shuttletv","https://shuttletv.gd/",movie)
assert not wrong["sourceOwnedDetailAttested"] and wrong["candidateRoute"] is None
assert wrong["diagnostic"]["documentClass"]=="cross_origin_redirect"
with patch.object(mod,"network_probe",return_value=(
    "timeout",b"","",""
)):
    unknown=mod.probe_one("shuttletv","https://shuttletv.gd/",movie)
assert unknown["transportClass"]=="timeout" and not unknown["sourceOwnedDetailAttested"]
assert unknown["diagnostic"]["documentClass"]=="transport_not_successful"
with patch.object(mod,"network_probe",return_value=(
    "http_2xx",b"<html><h1>Different work</h1></html>","text/html",
    "https://shuttletv.gd/movie/157336"
)):
    different=mod.probe_one("shuttletv","https://shuttletv.gd/",movie)
assert different["diagnostic"]["documentClass"]=="unrelated_main_heading"
assert not different["sourceOwnedDetailAttested"]
with patch.object(mod, "browser_binary", return_value="/usr/bin/chromium"):
    with patch.object(mod.subprocess, "run") as process:
        process.return_value.stdout = "<html><h1>Interstellar</h1></html>"
        process.return_value.returncode = 0
        # Browser H1 may improve diagnosis but never authorizes a provider,
        # since the final browser URL is NOT attested by --dump-dom.
        rendered = mod.browser_probe_heading("https://shuttletv.gd/movie/157336", movie)
assert rendered["renderedMainHeadingExact"] is True
assert rendered["finalBrowserOriginAttested"] is False
assert rendered["routeAuthority"] is False
with patch.object(mod, "browser_probe_heading", return_value=rendered):
    with patch.object(mod, "network_probe", return_value=(
        "http_2xx", b"<html><h1>Site home</h1></html>", "text/html",
        "https://shuttletv.gd/movie/157336",
    )):
        observed = mod.probe_one("shuttletv","https://shuttletv.gd/",movie,browser_diagnostic=True)
assert observed["browserObservation"]["renderedMainHeadingExact"] is True
assert observed["sourceOwnedDetailAttested"] is False
assert observed["candidateRoute"] is None


workflow=(ROOT/".github/workflows/provider-typed-catalogue-oracle.yml").read_text(encoding="utf-8")
for marker in (
    "python tests/provider_typed_catalogue_oracle_test.py",
    "python scripts/probe_typed_catalogue_oracle.py",
    ".github/triggers/provider-typed-catalogue-oracle.json",
    "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9",
    "persist-credentials: false",
    "contents: read",
):
    assert marker in workflow,marker
print("BRAIN_TYPED_CATALOGUE_ORACLE_CONTRACT_OK targets=2 fixtures=4 source_only=true native_media_certified=0")
