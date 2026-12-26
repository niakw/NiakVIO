#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
path=ROOT/"scripts/merge_residential_provider_replay.py"
spec=importlib.util.spec_from_file_location("merge_residential_replay",path)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

waf={"rows":[{"provider":"yflix","lane":"movie"}]}
replay={
    "providers":["yflix"],
    "raw_providers":["yflix"],
    "playable_providers":["yflix"],
    "verified_providers":["yflix"],
    "wrong_content_providers":[],
    "rows":[{
        "provider_id":"yflix","semantic_type":"movie","status":"OK",
        "provider_artifact_sha256":"a"*64,
        "debug_stage":"provider_returned_streams","raw":2,"playable":1,"verified":1,
        "contradictions":0,"identity_safe":True,
        "samples":[
            {"fixture_title":"secret title","status":"no_streams","debug_stage":"provider_waf_challenge","debug_progress_stage":"lookup_only",
             "debug_tmdb_metadata":{"host":"api.themoviedb.org","configuredTimeoutMs":15000,"attempts":3,"failureCount":3,
                 "lastFailure":{"event":"fetch_failed","error":"TimeoutError","errorCode":"UND_ERR_CONNECT_TIMEOUT","status":0,"timeoutMs":15000,"durationMs":45000}}},
            {"fixture_title":"another secret","status":"OK","debug_stage":"provider_returned_streams","debug_progress_stage":"chain_reached"},
        ],
        "debug_fetches":[{"url":"https://private.example/?token=must-not-persist"}],
    },{
        "provider_id":"vidnest","semantic_type":"movie","status":"no_streams",
        "provider_artifact_sha256":"b"*64,
        "debug_stage":"provider_network_http_error","raw":0,"playable":0,"verified":0,
        "contradictions":0,"identity_safe":True,
        "samples":[{"fixture_title":"third secret","status":"no_streams","debug_stage":"provider_network_http_error","debug_progress_stage":"none"}],
        "debug_fetches":[
            {"url":"https://vidnest.fun/api/stream?tmdb_id=42&token=must-not-persist&e=OpaqueEmbedToken1234567890abcdef","method":"GET","status":403,"challenge":""},
            {"url":"https://api.themoviedb.org/3/movie/42?api_key=must-not-persist","method":"GET","status":401},
        ],
    }],
    "machine":"must-not-persist",
    "publicIp":"203.0.113.99",
}
merged=mod.merge(waf,replay)
summary=merged["residentialProviderReplay"]
assert summary["verifiedProviders"]==["yflix"],summary
assert summary["rows"][0]["verified"]==1,summary
assert summary["rows"][0]["providerArtifactSha256"]=="a"*64,summary
assert summary["providerBundleDigestAuthority"]=="executed-global-vf-published-bytes",summary
assert summary["rows"][0]["identitySafe"] is True,summary
assert summary["rows"][0]["sampleCount"]==2,summary
assert summary["rows"][0]["sampleDebugStages"]==["provider_returned_streams","provider_waf_challenge"],summary
assert summary["rows"][0]["sampleStatuses"]==["no_streams","ok"],summary
assert summary["rows"][0]["sampleProgressStages"]==["chain_reached","lookup_only"],summary
tmdb=summary["rows"][0]["tmdbMetadata"]
assert tmdb["host"]=="api.themoviedb.org",tmdb
assert tmdb["configuredTimeoutMs"]==15000,tmdb
assert tmdb["attempts"]==3 and tmdb["failureCount"]==3,tmdb
assert tmdb["failures"][0]["error"]=="TimeoutError",tmdb
assert tmdb["failures"][0]["timeoutMs"]==15000,tmdb
serialized=repr(merged)
assert "must-not-persist" not in serialized
assert "203.0.113.99" not in serialized
assert "debug_fetches" not in serialized
assert "secret title" not in serialized
assert "another secret" not in serialized
vidnest=summary["rows"][1]
assert "lastFailedFetch" not in summary["rows"][0],summary["rows"][0]
trace=vidnest["lastFailedFetch"]
assert trace["url"]=="https://vidnest.fun/api/stream?tmdb_id=42&token=redacted&e=redacted",trace
assert "OpaqueEmbedToken1234567890abcdef" not in serialized
assert trace["httpStatus"]==403,trace
assert trace["error"]=="HttpStatusError",trace
assert trace["errorCode"]=="",trace
assert trace["challenge"]=="",trace
log_lines=mod._failed_fetch_log_lines(summary)
assert len(log_lines)==1 and "provider=vidnest" in log_lines[0],log_lines
assert "http_status=403" in log_lines[0] and "url=https://vidnest.fun/api/stream?tmdb_id=42&token=redacted&e=redacted" in log_lines[0],log_lines
assert "must-not-persist" not in repr(log_lines),log_lines
assert summary["privacy"]["residentialPublicIpPersisted"] is False

print("residential full-provider replay privacy contract passed")
