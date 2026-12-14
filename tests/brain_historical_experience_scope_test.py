#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts/build_brain_repair_experience.py"
spec=importlib.util.spec_from_file_location("brain_repair_experience_history",SCRIPT)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

patch={
    "search_request_plan":[{
        "base":"https://green.example",
        "route":"/search?q={query}",
        "requestSpec":{
            "method":"GET",
            "headers":{"Accept":"text/html","User-Agent":"UA/1.0"},
        },
        "proofModelVersion":5,
        "semanticTypes":["movie"],
    }],
    "provider_value_plan":[{
        "proofModelVersion":5,
        "semanticTypes":["tv"],
        "steps":[{
            "base":"https://green.example",
            "route":"/api/player/{id}",
            "requestSpec":{
                "method":"GET",
                "headers":{"Accept":"application/json"},
            },
            "role":"player",
            "responseKind":"json",
            "streamProof":True,
        }],
    }],
    "api_recipe":{
        "proofModelVersion":5,
        "base":"https://api.green.example",
        "movieRoute":"/movie/{tmdbId}",
        "movieRequest":{
            "method":"GET",
            "headers":{"Accept":"application/json","Referer":"https://green.example/"},
        },
    },
}
recipes=mod.proof_owned_patch_recipes(patch)
assert any(row["route"]=="/search?q={query}" and row["semanticType"]=="movie" for row in recipes),recipes
assert any(row["route"]=="/api/player/{id}" and row["semanticType"]=="tv" for row in recipes),recipes
assert any(row["route"]=="/movie/{tmdbId}" and row["semanticType"]=="movie" for row in recipes),recipes
assert all(row["executable"] is True for row in recipes)

with tempfile.TemporaryDirectory() as directory:
    td=Path(directory)
    good=td/"good.json"
    good.write_text(json.dumps({
        "schemaVersion":1,
        "role":"historical-repair-prior-only",
        "sourceScope":"NiakVIO project chats + repository history, technical only",
        "safety":{"directMutationAuthority":False,"publicationAuthority":False},
        "cases":[{
            "id":"case-1",
            "providers":["demo"],
            "symptomFamilies":["no_streams"],
            "failureClass":"route_proven_gap",
            "solutionClass":"replay_proven_routes",
            "transferableSignals":["route exists"],
            "avoid":["blind rediscovery"],
            "evidence":["project-chat","repo-history"],
            "lesson":"Reuse validated NiakVIO technical history as prior only.",
        }],
    }),encoding="utf-8")
    rows=mod.load_historical_cases(good)
    assert len(rows)==1 and rows[0]["id"]=="case-1"

    foreign=td/"foreign.json"
    foreign.write_text(json.dumps({
        "schemaVersion":1,
        "role":"historical-repair-prior-only",
        "sourceScope":"Other GPT project",
        "safety":{"directMutationAuthority":False,"publicationAuthority":False},
        "cases":[],
    }),encoding="utf-8")
    try:
        mod.load_historical_cases(foreign)
    except ValueError as exc:
        assert "NiakVIO-only" in str(exc)
    else:
        raise AssertionError("cross-project historical source was accepted")

    personal=td/"personal.json"
    personal.write_text(json.dumps({
        "schemaVersion":1,
        "role":"historical-repair-prior-only",
        "sourceScope":"NiakVIO project chats + repository history, technical only",
        "safety":{"directMutationAuthority":False,"publicationAuthority":False},
        "cases":[{
            "id":"bad",
            "failureClass":"x",
            "solutionClass":"y",
            "evidence":["project-chat"],
            "personalLocation":"forbidden",
        }],
    }),encoding="utf-8")
    try:
        mod.load_historical_cases(personal)
    except ValueError as exc:
        assert "non-whitelisted" in str(exc)
    else:
        raise AssertionError("non-technical/personal field was accepted")

seed=json.loads((ROOT/"automation/brain-historical-experience-seed.json").read_text(encoding="utf-8"))
assert seed["role"]=="historical-repair-prior-only"
assert seed["sourceScope"].startswith("NiakVIO project chats + repository history")
assert seed["safety"]["directMutationAuthority"] is False
assert seed["safety"]["publicationAuthority"] is False
identity_case = next(
    case for case in seed["cases"]
    if case.get("id") == "hist-2026-12-02-current-positive-media-no-source-identity"
)
assert identity_case["providers"] == ["global"]
assert identity_case["failureClass"] == "content_identity_gap"
assert identity_case["solutionClass"] == "source_owned_identity_provenance_replay"
assert identity_case["evidence"] == ["repo-history"]
assert any("requested TMDB title" in value for value in identity_case["avoid"])
assert mod.load_historical_cases() and any(
    case["id"] == identity_case["id"] for case in mod.load_historical_cases()
)


remat_id = "hist-2026-12-14-repeatable-providerbase-candidate-not-published"
remat = [case for case in seed["cases"] if case.get("id") == remat_id]
assert len(remat) == 1
remat_case = next(row for row in mod.load_historical_cases() if row["id"] == remat_id)
saved = json.loads((ROOT / "automation/brain-repair-experience.json").read_text(encoding="utf-8"))
replayed = [row for row in saved["historicalCases"] if row["id"] == remat_id]
assert len(replayed) == 1 and replayed[0] == remat_case
assert remat_case["providers"] == ["mugiwarastream", "webflix"]
assert remat_case["solutionClass"] == "repeatable_providerbase_rematerialization_then_source_pinned_native_byte_join"
assert saved["safety"]["directMutationAuthority"] is False
assert "production manifest files have other digests" in remat_case["transferableSignals"][1]
assert "no publication" in remat_case["transferableSignals"][2].lower()
assert all("FULL OK" not in marker or "native" in marker.lower() for marker in remat_case["avoid"])

targeted_sweep = (ROOT / ".github/workflows/provider-repair-fast-targeted.yml").read_text(encoding="utf-8")
push_only = targeted_sweep.split("  workflow_dispatch:", 1)[0]
assert "- automation/brain-historical-experience-seed.json" not in push_only, (
    "historical prior-only memory updates must not blindly repeat the fixed source batch"
)
assert "  workflow_dispatch:" in targeted_sweep

print("Brain historical NiakVIO experience and privacy-scope contract passed")
