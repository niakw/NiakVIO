#!/usr/bin/env python3
from pathlib import Path
import json
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
script=ROOT/"scripts/build_provider_repair_batch_plan.py"

status={
  "runId":123,
  "triggerSha":"abc",
  "authorityRediscoveryQueue":["e"],
  "providers":[
    {"provider":"a","status":"CHAIN REACHED","brainCheckRequired":True,"declaredLanes":["movie"],"currentVerifiedLanes":[],"dominantIssue":"provider_network_zero_result","evidenceDepth":["movie=chain_reached"]},
    {"provider":"b","status":"CHAIN REACHED","brainCheckRequired":True,"declaredLanes":["movie"],"currentVerifiedLanes":[],"dominantIssue":"provider_network_zero_result","evidenceDepth":["movie=chain_reached"]},
    {"provider":"c","status":"HARNESS/ENV BLOCKED","brainCheckRequired":True,"declaredLanes":["anime"],"currentVerifiedLanes":[],"dominantIssue":"provider_waf_challenge","evidenceDepth":["anime=none"],"harnessTransportClass":"residential-exit-all-challenged"},
    {"provider":"d","status":"HARNESS MISMATCH","brainCheckRequired":True,"declaredLanes":["anime"],"currentVerifiedLanes":[],"dominantIssue":"provider_waf_challenge","evidenceDepth":["anime=lookup_only"],"harnessTransportClass":"browser-profile-only"},
    {"provider":"e","status":"PROVIDER NETWORK BLOCKED","brainCheckRequired":True,"declaredLanes":["movie"],"currentVerifiedLanes":[],"dominantIssue":"provider_network_http_error","evidenceDepth":["movie=lookup_only"]},
    {"provider":"f","status":"PROVIDER NETWORK BLOCKED","brainCheckRequired":True,"declaredLanes":["movie"],"currentVerifiedLanes":[],"dominantIssue":"provider_network_exception","evidenceDepth":["movie=none"]},
    {"provider":"green","status":"FULL OK","brainCheckRequired":False,"declaredLanes":["movie"],"currentVerifiedLanes":["movie"],"dominantIssue":"","evidenceDepth":[]},
    {"provider":"carry","status":"FULL OK","brainCheckRequired":False,"declaredLanes":["movie"],"currentVerifiedLanes":["movie"],"dominantIssue":"","evidenceDepth":[]},
    {"provider":"cleared","status":"FULL OK","brainCheckRequired":False,"declaredLanes":["movie"],"currentVerifiedLanes":["movie"],"dominantIssue":"","evidenceDepth":[]},
  ]
}
sharded={
  "rows":[
    {"provider_id":"green","semantic_type":"movie","streams_returned":3,"announced_variant_candidates":20,"announced_quality_heights":[480,720,1080,2160],"variant_fanout_state":"returned-subset"},
    {"provider_id":"cleared","semantic_type":"movie","streams_returned":4,"announced_variant_candidates":1,"announced_quality_heights":[1080],"variant_fanout_state":"fanout-observed"},
  ]
}
fallback={
  "rows":[
    {"provider_id":"carry","semantic_type":"movie","streams_returned":1,"announced_variant_candidates":8,"announced_quality_heights":[480,720,1080],"variant_fanout_state":"returned-subset"},
    {"provider_id":"cleared","semantic_type":"movie","streams_returned":1,"announced_variant_candidates":6,"announced_quality_heights":[480,720,1080],"variant_fanout_state":"returned-subset"},
  ]
}
overrides={
  "provider_patches":{
    "a":{"source_runtime_family":"catalogue-html-embed"},
    "b":{"source_runtime_family":"catalogue-html-embed"},
    "c":{"source_runtime_family":"dle-html"},
    "d":{"source_runtime_family":"dle-html"},
    "e":{"source_runtime_family":"site-html"},
    "f":{"source_runtime_family":"alternate-html"},
  },
  "provider_capabilities":{
    "a":{"strategy":"html_scraper"},
    "b":{"strategy":"html_scraper"},
    "c":{"strategy":"html_scraper"},
    "d":{"strategy":"html_scraper"},
    "e":{"strategy":"html_scraper"},
    "f":{"strategy":"html_scraper"},
  }
}
with tempfile.TemporaryDirectory() as td:
    td=Path(td)
    sp=td/"status.json"; cp=td/"sharded.json"; fp=td/"fallback.json"; op=td/"overrides.json"; out=td/"plan.json"
    mp=td/"manifest.json"; vp=td/"vf-manifest.json"
    mp.write_text('{"scrapers":[]}',encoding="utf-8"); vp.write_text('{"scrapers":[]}',encoding="utf-8")
    sp.write_text(json.dumps(status),encoding="utf-8")
    cp.write_text(json.dumps(sharded),encoding="utf-8")
    fp.write_text(json.dumps(fallback),encoding="utf-8")
    op.write_text(json.dumps(overrides),encoding="utf-8")
    subprocess.run([
        sys.executable,str(script),
        "--status",str(sp),
        "--sharded-census",str(cp),
        "--fallback-sharded-census",str(fp),
        "--overrides",str(op),
        "--manifest",str(mp),
        "--vf-manifest",str(vp),
        "--output",str(out),
    ],check=True)
    plan=json.loads(out.read_text(encoding="utf-8"))

assert plan["unresolvedProviderCount"]==8
assert plan["dynamicVariantProviderCount"]==2
assert plan["dynamicVariantProviders"]==["carry","green"]
assert plan["dynamicVariantCurrentObservedProviders"]==["cleared","green"]
assert plan["dynamicVariantFallbackUsed"] is True
assert plan["groupCount"]==6
groups={row["repairScope"]:row for row in plan["groups"] if row["repairScope"]!="harness-compatibility"}
harness={row["transportSignature"]:row for row in plan["groups"] if row["repairScope"]=="harness-compatibility"}
assert groups["terminal-extraction"]["providers"]==["a","b"]
assert groups["terminal-extraction"]["runtimeFamilySignature"]=="catalogue-html-embed"
assert groups["terminal-extraction"]["providerLocalFallback"]=="only-after-shared-profile-failure"
assert harness["residential-exit-all-challenged"]["providers"]==["c"]
assert harness["browser-profile-only"]["providers"]==["d"]
assert harness["residential-exit-all-challenged"]["harnessTransportClasses"]==["residential-exit-all-challenged"]
assert harness["browser-profile-only"]["harnessTransportClasses"]==["browser-profile-only"]
transport=[row for row in plan["groups"] if row["repairScope"]=="transport"]
assert {row["runtimeFamilySignature"]:row["providers"] for row in transport}=={
    "site-html":["e"], "alternate-html":["f"]
}
assert {row["runtimeFamilySignature"] for row in transport}=={"site-html","alternate-html"}
assert all(row["transportSignature"]=="not-applicable" for row in transport)
assert sorted({depth for row in transport for depth in row["evidenceDepths"]})==["lookup","none"]
assert sorted({issue for row in transport for issue in row["dominantIssues"]})==["network_exception","network_http_error"]
assert groups["variant-coverage"]["providers"]==["carry","green"]
assert groups["variant-coverage"]["dynamicVariantProviders"]==["carry","green"]
assert "cleared" not in plan["dynamicVariantProviders"]
assert groups["variant-coverage"]["selectionAuthorities"]==["provider-census-sharded-latest.json:dynamic-variant-debt"]
print("Provider repair batch plan grouping passed")


# Regression: old completeness evidence must not reintroduce a provider whose
# current lifecycle is DISABLED, including contradictory stale Brain flags.
with tempfile.TemporaryDirectory() as td:
    td=Path(td)
    sp=td/"status.json"; cp=td/"sharded.json"; fp=td/"fallback.json"; op=td/"overrides.json"; out=td/"plan.json"
    mp=td/"manifest.json"; vp=td/"vf-manifest.json"
    mp.write_text('{"scrapers":[]}',encoding="utf-8"); vp.write_text('{"scrapers":[]}',encoding="utf-8")
    off_status={"runId":124,"triggerSha":"def","lifecycleDisabledQueue":["ledger-off"],"providers":[
        {"provider":"status-off","status":"DISABLED","brainCheckRequired":True},
        {"provider":"ledger-off","status":"FULL OK","brainCheckRequired":True},
        {"provider":"still-live","status":"FULL OK","brainCheckRequired":False},
    ]}
    def variant(pid):
        return {"provider_id":pid,"semantic_type":"movie","streams_returned":1,"announced_variant_candidates":4,"variant_fanout_state":"returned-subset"}
    sp.write_text(json.dumps(off_status)); cp.write_text(json.dumps({"rows":[variant("status-off"),variant("still-live")]}))
    fp.write_text(json.dumps({"rows":[variant("ledger-off")]})); op.write_text("{}")
    subprocess.run([sys.executable,str(script),"--status",str(sp),"--sharded-census",str(cp),"--fallback-sharded-census",str(fp),"--overrides",str(op),"--manifest",str(mp),"--vf-manifest",str(vp),"--output",str(out)],check=True)
    result=json.loads(out.read_text())
    assert result["dynamicVariantProviders"]==["still-live"],result
    assert result["lifecycleSuppressedDynamicProviders"]==["ledger-off","status-off"],result
    assert result["unresolvedProviderCount"]==1,result
    assert result["groups"][0]["providers"]==["still-live"],result
print("Disabled lifecycle overrides retained variant debt")


# Causal family identity must include issue/depth, not only runtime topology.
# Otherwise zero-result, timeout and different evidence frontiers collapse into
# one oracle and unrelated siblings are incorrectly deferred.
with tempfile.TemporaryDirectory() as td:
    td=Path(td)
    sp=td/"status.json"; cp=td/"sharded.json"; op=td/"overrides.json"; out=td/"plan.json"
    mp=td/"manifest.json"; vp=td/"vf-manifest.json"
    mp.write_text('{"scrapers":[]}',encoding="utf-8"); vp.write_text('{"scrapers":[]}',encoding="utf-8")
    causal_status={
      "runId":125,
      "triggerSha":"ghi",
      "providers":[
        {"provider":"zero-lookup","status":"NO PROOF","brainCheckRequired":True,"repairEligible":True,
         "declaredLanes":["movie"],"currentVerifiedLanes":[],"dominantIssue":"provider_network_zero_result",
         "evidenceDepth":["movie=lookup_only"]},
        {"provider":"timeout-lookup","status":"NO PROOF","brainCheckRequired":True,"repairEligible":True,
         "declaredLanes":["movie"],"currentVerifiedLanes":[],"dominantIssue":"timeout",
         "evidenceDepth":["movie=lookup_only"]},
        {"provider":"zero-chain","status":"NO PROOF","brainCheckRequired":True,"repairEligible":True,
         "declaredLanes":["movie"],"currentVerifiedLanes":[],"dominantIssue":"provider_network_zero_result",
         "evidenceDepth":["movie=chain_reached"]},
      ],
    }
    causal_overrides={
      "provider_patches":{
        provider:{"source_runtime_family":"mixed-embed-family"}
        for provider in ("zero-lookup","timeout-lookup","zero-chain")
      },
      "provider_capabilities":{
        provider:{"strategy":"mixed_embed_resolver"}
        for provider in ("zero-lookup","timeout-lookup","zero-chain")
      },
    }
    sp.write_text(json.dumps(causal_status)); cp.write_text('{"rows":[]}'); op.write_text(json.dumps(causal_overrides))
    subprocess.run([
        sys.executable,str(script),"--status",str(sp),"--sharded-census",str(cp),
        "--overrides",str(op),"--manifest",str(mp),"--vf-manifest",str(vp),
        "--output",str(out)
    ],check=True)
    causal_plan=json.loads(out.read_text())
    assert causal_plan["groupCount"]==3,causal_plan
    by_provider={row["providers"][0]:row for row in causal_plan["groups"]}
    assert by_provider["zero-lookup"]["causalIssueSignature"]=="network_zero_result",by_provider
    assert by_provider["zero-lookup"]["evidenceDepthSignature"]=="lookup",by_provider
    assert by_provider["timeout-lookup"]["causalIssueSignature"]=="timeout",by_provider
    assert by_provider["timeout-lookup"]["evidenceDepthSignature"]=="lookup",by_provider
    assert by_provider["zero-chain"]["causalIssueSignature"]=="network_zero_result",by_provider
    assert by_provider["zero-chain"]["evidenceDepthSignature"]=="chain",by_provider
    assert all("runtime:mixed-embed-family" in row["groupId"] for row in causal_plan["groups"])
    assert len({row["groupId"] for row in causal_plan["groups"]})==3
print("Provider causal family signature split passed")


# Active manifest providers missing from the last census must stay in the
# replay lane on every rebuild instead of disappearing from coverage.
with tempfile.TemporaryDirectory() as td:
    td=Path(td)
    sp=td/"status.json"; cp=td/"sharded.json"; op=td/"overrides.json"; out=td/"plan.json"
    mp=td/"manifest.json"; vp=td/"vf-manifest.json"
    pending_status={"runId":126,"triggerSha":"jkl","providers":[
        {"provider":"known","status":"FULL OK","brainCheckRequired":False},
    ]}
    pending_manifest={"scrapers":[
        {"id":"NEWPENDING","enabled":True},
        {"id":"DISABLEDPENDING","enabled":False},
    ]}
    pending_vf={"scrapers":[{"id":"VFPENDING","enabled":True}]}
    pending_overrides={
        "provider_patches":{
            "newpending":{"capability":"mixed_embed_resolver"},
            "vfpending":{"capability":"api_stream_resolver"},
        },
        "provider_capabilities":{
            "newpending":{"strategy":"mixed_embed_resolver"},
            "vfpending":{"strategy":"api_stream_resolver"},
        },
    }
    sp.write_text(json.dumps(pending_status)); cp.write_text('{"rows":[]}')
    op.write_text(json.dumps(pending_overrides))
    mp.write_text(json.dumps(pending_manifest)); vp.write_text(json.dumps(pending_vf))
    subprocess.run([
        sys.executable,str(script),"--status",str(sp),"--sharded-census",str(cp),
        "--overrides",str(op),"--manifest",str(mp),"--vf-manifest",str(vp),
        "--output",str(out)
    ],check=True)
    pending_plan=json.loads(out.read_text())
    pending_groups=pending_plan["groups"]
    assert pending_plan["unresolvedProviderCount"]==2,pending_plan
    assert {row["repairScope"] for row in pending_groups}=={"candidate-replay"},pending_plan
    assert sorted(p for row in pending_groups for p in row["providers"])==["newpending","vfpending"],pending_plan
    assert all(row["causalIssueSignature"]=="live_native_validation_pending" for row in pending_groups),pending_plan
    assert all(row["providerLocalFallback"]=="only-after-shared-profile-failure" for row in pending_groups)
print("Active manifest providers missing from census stay in replay coverage")


# source_pinned_decoder_unit_attestation: recent, exact current published JS,
# two decoded video+audio endpoints and a missing-episode negative only.
import hashlib
import importlib.util
from datetime import datetime, timezone, timedelta
spec = importlib.util.spec_from_file_location("brain_decoder_witness_plan", script)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
with tempfile.TemporaryDirectory() as working:
    witness_root = Path(working)
    (witness_root / "providers").mkdir()
    (witness_root / "automation").mkdir()
    code = b"module.exports={getStreams:async()=>[]};\n"
    (witness_root / "providers" / "sample.js").write_bytes(code)
    manifest = {"scrapers": [{"id": "sample", "enabled": True,
               "filename": "providers/sample.js", "canonicalSupportedTypes": ["anime"]}]}
    (witness_root / "manifest.json").write_text(json.dumps(manifest))
    observed = datetime(2026, 12, 18, 5, 0, tzinfo=timezone.utc)
    safe = {"schemaVersion": 1, "scope": "read_only_published_js_real_ffmpeg",
            "providerId": "sample", "mediaType": "anime",
            "observedAtUtc": observed.isoformat(),
            "providerJsSha256": hashlib.sha256(code).hexdigest(),
            "officialNuvioTvDecoded": False, "catalogueContentIdentityVerified": False,
            "providerRepairAccepted": False, "productionPublicationAuthority": False,
            "distinctMediaHostPaths": True, "realDecodedEpisodes": 2,
            "negativeControlsPassed": 1,
            "fixtures": [{"verdict": "decoded", "sourceCoordinateMatched": True,
                          "workerStreamCount": 1, "workerBudgetDenied": 0,
                          "decode": {"verdict": "real_video_and_audio_decoded",
                                     "decodedFrames": 49, "videoCodec": "h264", "audioCodec": "aac"}}
                         for _ in range(2)],
            "negativeFixtures": [{"verdict": "expected_zero", "workerStreamCount": 0}]}
    receipt = witness_root / "automation" / "brain-source-pinned-ffmpeg-decoder-witness-fixture.json"
    def attest(payload, at=observed):
        receipt.write_text(json.dumps(payload))
        return mod.read_current_byte_decoder_witnesses(witness_root, now=at)
    proven = attest(safe)
    assert list(proven) == ["sample"] and proven["sample"]["decodedEpisodes"] == 2, proven
    assert proven["sample"]["officialNativeDecoderVerified"] is False
    assert proven["sample"]["automaticPublicationAllowed"] is False
    assert attest({**safe, "providerJsSha256": "0" * 64}) == {}, "mismatching JS bytes must expire"
    assert attest({**safe, "realDecodedEpisodes": 1}) == {}, "do not certify one episode as two"
    assert attest({**safe, "distinctMediaHostPaths": False}) == {}, "two routes may duplicate one media"
    assert attest({**safe, "negativeControlsPassed": 0}) == {}, "missing-episode control required"
    assert attest({**safe, "officialNuvioTvDecoded": True}) == {}, "external FFmpeg must not claim native"
    assert attest({**safe, "catalogueContentIdentityVerified": True}) == {}, "FFmpeg has no work ID"
    assert attest({**safe, "providerRepairAccepted": True}) == {}, "FFmpeg cannot accept Repair"
    assert attest({**safe, "productionPublicationAuthority": True}) == {}, "FFmpeg cannot publish"
    assert attest({**safe, "fixtures": [{**safe["fixtures"][0], "decode": {
        **safe["fixtures"][0]["decode"], "decodedFrames": 0}}, safe["fixtures"][1]]}) == {}, "HTTP only isn't decoded"
    assert attest(safe, observed + timedelta(days=15)) == {}, "stale source witness must expire"
    (witness_root / "providers" / "sample.js").write_bytes(code + b"//changed")
    assert attest(safe) == {}, "changed published JS invalidates historical media proof"
    (witness_root / "providers" / "sample.js").write_bytes(code)
    manifest["scrapers"][0]["enabled"] = False
    (witness_root / "manifest.json").write_text(json.dumps(manifest))
    assert attest(safe) == {}, "disabled providers stay off even with historical media"
print("FIELD_SOURCE_PINNED_DECODER_PLANNER source_hash=true decoded_frames=true negative_episode=true stale_false=true disabled_false=true native_not_claimed=true")
