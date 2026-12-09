#!/usr/bin/env python3
"""Regression: native current-byte proof uses canonical fixtures and semantic lanes."""
from __future__ import annotations
import importlib.util
import hashlib
import json
import subprocess
import tempfile
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
SCRIPT=ROOT/"scripts/select_native_target_fixtures.py"
spec=importlib.util.spec_from_file_location("native_target_fixture_selection",SCRIPT)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

rotating=["barbie-2023","stranger-things-2016-s01e01","sakamoto-days-2025-s01e01"]
for slug in rotating:
    row=mod.fixture_by_slug(slug)
    assert row["slug"]==slug and str(row["tmdbId"]).isdigit()
    assert mod.canonical_lane(row) in {"movie","tv","anime"}
assert [mod.canonical_lane(mod.fixture_by_slug(x)) for x in rotating]==["movie","tv","anime"]
manifest={"scrapers":[
    {"id":"ANIME_ONLY","enabled":True,"supportedTypes":["anime","tv"],"canonicalSupportedTypes":["anime"]},
    {"id":"MOVIE_SERIES","enabled":True,"supportedTypes":["movie","tv"]},
    {"id":"ALL_TYPES","enabled":True,"supportedTypes":["movie","tv","anime"]},
    {"id":"DISABLED","enabled":False,"supportedTypes":["anime"]},
]}
assert mod.select(manifest,"anime-only",rotating)==[rotating[2]]
assert mod.select(manifest,"movie_series",rotating)==rotating[:2]
assert mod.select(manifest,"all-types",rotating)==rotating
for name in ("disabled","missing"):
    try: mod.select(manifest,name,rotating)
    except ValueError: pass
    else: raise AssertionError("disabled or missing provider must fail closed")
try: mod.select(manifest,"anime-only",rotating[:2])
except ValueError: pass
else: raise AssertionError("incompatible target must not silently skip proof")

# Retest -> official TV must replay the SAME source-pinned positive work before
# the independent rotating work, without turning transport into identity proof.
with tempfile.TemporaryDirectory() as d:
    from copy import deepcopy
    temp=Path(d)
    (temp/"providers").mkdir()
    provider_js=temp/"providers"/"safe-provider.js"
    provider_js.write_bytes(b"synthetic-runtime-source-bytes-for-test")
    digest=hashlib.sha256(provider_js.read_bytes()).hexdigest()
    safe_manifest={"scrapers":[{
        "id":"SAFE-PROVIDER", "enabled":True,
        "supportedTypes":["movie","tv"],
        "filename":"providers/safe-provider.js",
    }]}
    manifest_path=temp/"manifest.json"
    manifest_path.write_text(json.dumps(safe_manifest),encoding="utf-8")
    positive=mod.fixture_by_slug("health-movie-157336")
    baseline=["barbie-2023","stranger-things-2016-s01e01"]
    retest={
        "resolved_scope":"explicit", "selected_providers":["safe-provider"],
        "rows":[{
            "provider_id":"safe-provider","semantic_type":"movie",
            "status":"playable_unverified","playable":2,
            "contradictions":0,"identity_safe":True,
            "fixture":dict(positive),
        }],
    }
    source={
        "proofAuthority":False,"publicationAuthority":False,
        "sourceNiakvioSha":"a"*40,"sourceCensusRunId":"123456-retest",
        "rows":[{
            "provider":"safe-provider","lane":"movie",
            "providerArtifactSha256":digest,"status":"playable_unverified",
            "playable":2,"verified":0,"proofAuthority":False,
            "publicationAuthority":False,"nativePlaybackAuthority":False,
            "fixture":{"tmdbId":"157336","mediaType":"movie","season":0,"episode":0},
        }],
    }
    result,chosen=mod.select_with_retest(
        safe_manifest,"safe-provider",baseline,manifest_path,retest,source,root=temp,
    )
    assert chosen==["health-movie-157336"],(chosen,result)
    assert result==["health-movie-157336",*baseline],result
    assert len({mod.canonical_lane(mod.fixture_by_slug(x)) for x in result})==2
    # Verified status may schedule a fixture but does NOT grant new FULL OK.
    verified_report=deepcopy(retest)
    verified_source=deepcopy(source)
    verified_report["rows"][0]["status"]="playable_verified"
    verified_source["rows"][0]["status"]="playable_verified"
    assert mod.select_with_retest(
        safe_manifest,"safe-provider",baseline,manifest_path,verified_report,verified_source,root=temp,
    )[0]==result

    def baseline_only(report=retest,evidence=source):
        a,b=mod.select_with_retest(
            safe_manifest,"safe-provider",baseline,manifest_path,report,evidence,root=temp,
        )
        assert a==baseline and b==[],(a,b)

    # A previous media-positive provider asset can still identify a canonical
    # WORK when source bytes have changed. This is diagnostic scheduling, not
    # current-byte proof, so the exact positive list must remain empty.
    previous=deepcopy(source)
    previous["rows"][0]["providerArtifactSha256"]=hashlib.sha256(
        b"real-looking-previous-provider-asset-bytes"
    ).hexdigest()
    historical_result, historical_current=mod.select_with_retest(
        safe_manifest,"safe-provider",baseline,manifest_path,retest,previous,root=temp,
    )
    assert historical_current==[],historical_current
    assert historical_result==["health-movie-157336",*baseline],historical_result
    assert mod.replay_positive_retest_fixtures(
        safe_manifest,"safe-provider",manifest_path,retest,previous,root=temp,
    )==[]
    assert mod.replay_positive_retest_fixtures(
        safe_manifest,"safe-provider",manifest_path,retest,previous,root=temp,
        historical_scheduling_only=True,
    )==["health-movie-157336"]
    (temp/"retest.json").write_text(json.dumps(retest),encoding="utf-8")
    historical_file=temp/"historical.json"
    historical_file.write_text(json.dumps(previous),encoding="utf-8")
    historical_call=subprocess.run([
        sys.executable,str(SCRIPT),"--manifest",str(manifest_path),
        "--provider","safe-provider",
        "--fixture",baseline[0],"--fixture",baseline[1],
        "--retest-results",str(temp/"retest.json"),
        "--retest-evidence",str(historical_file),
    ],text=True,capture_output=True)
    assert historical_call.returncode == 0
    assert historical_call.stdout.splitlines()==historical_result
    assert "comparable_positives=0" in historical_call.stderr
    assert "historical_fixture_candidates=1" in historical_call.stderr
    assert "historical_proof_reused=false" in historical_call.stderr

    # Archived Retest proof for a work no longer present in the latest
    # Retest: retain the canonical TMDB work as a test choice ONLY.
    # This specifically covers the Nakios/The Colony signature.
    archived_history={
        "schemaVersion":1,
        "authority":"historical-exact-bundle-diagnostics-only",
        "proofAuthority":False, "publicationAuthority":False,
        "rows":[{
            "provider":"safe-provider", "lane":"movie",
            "sourceNiakvioSha":"a"*40, "sourceCensusRunId":"44509646250-retest",
            "providerArtifactSha256":hashlib.sha256(b"previous-real-parent").hexdigest(),
            "status":"playable_unverified", "playable":16, "raw":16,
            "verified":0, "identityReasons":["insufficient_identity_metadata"],
            "proofAuthority":False, "publicationAuthority":False,
            "nativePlaybackAuthority":False,
            "fixture":{"tmdbId":"760873","mediaType":"movie","season":0,"episode":0},
        }],
    }
    history_only_report={"resolved_scope":"explicit","selected_providers":["safe-provider"],"rows":[]}
    history_only_evidence={
        "proofAuthority":False,"publicationAuthority":False,
        "sourceNiakvioSha":"b"*40,"sourceCensusRunId":"123456-retest",
        "rows":[],
    }
    recovered=mod.replay_archived_positive_fixtures(
        safe_manifest,"safe-provider",manifest_path,archived_history,root=temp,
    )
    assert recovered==["colony-2021"],recovered
    selected,proof=mod.select_with_retest(
        safe_manifest,"safe-provider",baseline,manifest_path,
        history_only_report,history_only_evidence,
        root=temp,retest_history=archived_history,
    )
    assert selected==["colony-2021",*baseline] and proof==[],(selected,proof)
    with_history=temp/"archive.json"
    with_history.write_text(json.dumps(archived_history),encoding="utf-8")
    (temp/"retest.json").write_text(json.dumps(history_only_report),encoding="utf-8")
    (temp/"history-only-evidence.json").write_text(json.dumps(history_only_evidence),encoding="utf-8")
    on_cli=subprocess.run([
        sys.executable,str(SCRIPT),"--manifest",str(manifest_path),
        "--provider","safe-provider",
        "--fixture",baseline[0],"--fixture",baseline[1],
        "--retest-results",str(temp/"retest.json"),
        "--retest-evidence",str(temp/"history-only-evidence.json"),
        "--retest-history",str(with_history),
    ],text=True,capture_output=True,check=True)
    assert on_cli.stdout.splitlines()==selected,on_cli
    assert "archived_positive_works=1" in on_cli.stderr,on_cli.stderr
    # Bad historical proof or an ambiguous/contradictory fixture must not
    # select the archive; no owner-specific heuristics or fake confirmations.
    invalid=deepcopy(archived_history)
    invalid["rows"][0]["identityReasons"]=["strong_title_mismatch"]
    assert mod.replay_archived_positive_fixtures(
        safe_manifest,"safe-provider",manifest_path,invalid,root=temp,
    )==[]
    invalid=deepcopy(archived_history)
    invalid["rows"][0]["sourceCensusRunId"]="not-attested"
    assert mod.replay_archived_positive_fixtures(
        safe_manifest,"safe-provider",manifest_path,invalid,root=temp,
    )==[]
    invalid=deepcopy(archived_history)
    invalid["rows"][0]["nativePlaybackAuthority"]=True
    assert mod.replay_archived_positive_fixtures(
        safe_manifest,"safe-provider",manifest_path,invalid,root=temp,
    )==[]
    invalid=deepcopy(archived_history)
    invalid["rows"][0]["fixture"]["tmdbId"]="999999"
    assert mod.replay_archived_positive_fixtures(
        safe_manifest,"safe-provider",manifest_path,invalid,root=temp,
    )==[]
    invalid=deepcopy(archived_history)
    invalid["rows"][0]["raw"]=True
    assert mod.replay_archived_positive_fixtures(
        safe_manifest,"safe-provider",manifest_path,invalid,root=temp,
    )==[]
    invalid=deepcopy(safe_manifest)
    invalid["scrapers"][0]["enabled"]=False
    assert mod.replay_archived_positive_fixtures(
        invalid,"safe-provider",manifest_path,archived_history,root=temp,
    )==[]
    # Keep the canonical current Retest CSV/CLI fixture tests unmodified.
    bad_digest=deepcopy(source)
    bad_digest["rows"][0]["providerArtifactSha256"]="0"*64
    baseline_only(evidence=bad_digest)
    bad_source=deepcopy(source)
    bad_source["sourceNiakvioSha"]="not-an-exact-commit"
    baseline_only(evidence=bad_source)
    bad_fixture=deepcopy(retest)
    bad_fixture["rows"][0]["fixture"]["tmdbId"]="999999"
    baseline_only(report=bad_fixture)
    wrong_content=deepcopy(retest)
    wrong_content["rows"][0]["contradictions"]=1
    baseline_only(report=wrong_content)
    zero_playable=deepcopy(retest)
    zero_playable["rows"][0]["playable"]=0
    baseline_only(report=zero_playable)
    bad_authority=deepcopy(source)
    bad_authority["publicationAuthority"]=True
    baseline_only(evidence=bad_authority)
    deleted=deepcopy(safe_manifest)
    deleted["scrapers"][0]["enabled"]=False
    try:
        mod.select_with_retest(
            deleted,"safe-provider",baseline,manifest_path,retest,source,root=temp,
        )
    except ValueError:
        pass
    else:
        raise AssertionError("disabled provider must not receive positive media")
    # Exact same input/output contract as the source-pinned CI suite.
    report_file=temp/"retest.json"
    evidence_file=temp/"evidence.json"
    report_file.write_text(json.dumps(retest),encoding="utf-8")
    evidence_file.write_text(json.dumps(source),encoding="utf-8")
    run=subprocess.run([
        sys.executable,str(SCRIPT),"--manifest",str(manifest_path),
        "--provider","safe-provider",
        "--fixture",baseline[0],"--fixture",baseline[1],
        "--retest-results",str(report_file),
        "--retest-evidence",str(evidence_file),
    ],text=True,capture_output=True,check=True)
    assert run.stdout.splitlines()==result,run.stdout
    assert "comparable_positives=1" in run.stderr,run.stderr

for name in ("scripts/native_provider_identity_sidecar.cjs",
             "scripts/analyze_native_corpus_results.cjs"):
    source=(ROOT/name).read_text(encoding="utf-8")
    assert "canonicalFixture(root,fixtureSlug)" in source,name
node=ROOT/"tests/native_corpus_fixture_resolution_test.cjs"
subprocess.run(["node",str(node)],cwd=ROOT,check=True)
suite=(ROOT/"scripts/run_native_corpus_tv_suite.sh").read_text(encoding="utf-8")
assert "select_native_target_fixtures.py" in suite
assert "--retest-results" in suite and "--retest-evidence" in suite and "--retest-history" in suite
assert 'TARGETED_CANONICAL_FILTER=1' in suite
assert '"$TARGETED_CANONICAL_FILTER" = "1"' in suite
print("Canonical native fixture and semantic-lane matrix regression passed")
