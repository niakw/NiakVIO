#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts"/"classify_disabled_recovery_disposition.py"
spec=importlib.util.spec_from_file_location("disabled_recovery_disposition",SCRIPT)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def host(identity: str) -> dict:
    return {
        "playback_verified": True,
        "payload_verified": True,
        "content_identity_status": identity,
        "duration_identity_mismatch": False,
    }


health={
    "results":[{
        "canonical_id":"demo",
        "status":"healthy",
        "candidate_profile":{"required_fixture_categories":["movie","tv"]},
        "evidence":{"identity_verified_streams":2,"streams_playable":3},
        "tests":[
            {"fixture":{"category":"movie","title":"Movie"},"host_results":[host("unknown")]},
            {"fixture":{"category":"tv","title":"Series"},"host_results":[host("match"),host("match")]},
        ],
    }]
}
guidance={"rows":[],"publicationAuthority":False,"directMutationAuthority":False}
result=mod.classify(health,guidance,"demo",residential_transport_active=True)
assert result["aggregateHealthHealthy"] is True
assert result["currentDisabledHealthHealthy"] is False
assert result["identityVerifiedLanes"]==["tv"],result
assert result["missingIdentityVerifiedLanes"]==["movie"],result
assert result["nextAction"]=="identity_inconclusive_replay",result
assert result["repairRequired"] is False

health["results"][0]["tests"][0]["host_results"]=[host("match")]
result=mod.classify(health,guidance,"demo",residential_transport_active=True)
assert result["currentDisabledHealthHealthy"] is True
assert result["identityVerifiedLanes"]==["movie","tv"],result
assert result["missingIdentityVerifiedLanes"]==[],result
assert result["nextAction"]=="exact_playback_identity_replay",result

with_guidance={
    "rows":[{"providerId":"demo","strategy":"bounded"}],
    "publicationAuthority":False,
    "directMutationAuthority":False,
}
result=mod.classify(health,with_guidance,"demo",residential_transport_active=False)
assert result["nextAction"]=="bounded_learning_repair"
assert result["repairRequired"] is True
assert result["publicationAuthority"] is False
assert result["directMutationAuthority"] is False

# The seven recovery representatives must not spend Learning on a
# transport-inconclusive status, even when the LLM emitted a provider row.
transport_guidance={
    "rows":[
        {"providerId":"animekai","strategy":"mixed_embed_resolver"},
        {"providerId":"moviesmod","strategy":"proven-request-program-and-terminal-extraction"},
        {"providerId":"kehflix","strategy":"same-provider-candidate-program-replay"},
        {"providerId":"coflix","strategy":"search_detail_player_terminal_traversal"},
    ],
    "publicationAuthority":False,
    "directMutationAuthority":False,
}

def health_for(provider: str, status: str) -> dict:
    return {
        "results":[{
            "canonical_id":provider,
            "status":status,
            "candidate_profile":{"required_fixture_categories":["movie","tv"]},
            "evidence":{"identity_verified_streams":0,"streams_playable":0},
            "tests":[],
        }]
    }

for provider,status in (
    ("animekai","provider_unreachable"),
    ("moviesmod","blocked"),
    ("kehflix","blocked"),
    ("coflix","unavailable"),
):
    result=mod.classify(health_for(provider,status),transport_guidance,provider,residential_transport_active=False)
    assert result["nextAction"]=="transport_inconclusive_replay",(provider,status,result)
    assert result["repairRequired"] is False,(provider,status,result)
    assert result["transportInconclusive"] is True,(provider,status,result)
    assert result["guidanceSuppressedByTransport"] is True,(provider,status,result)
    assert result["brainGuidanceRows"]==1,(provider,status,result)
    assert result["brainAbstained"] is False,(provider,status,result)
    assert result["publicationAuthority"] is False and result["directMutationAuthority"] is False

for provider,status in (
    ("animekai","provider_unreachable"),
    ("moviesmod","blocked"),
    ("kehflix","blocked"),
    ("coflix","unavailable"),
):
    result=mod.classify(health_for(provider,status),guidance,provider,residential_transport_active=False)
    assert result["nextAction"]=="transport_inconclusive_replay",(provider,status,result)
    assert result["repairRequired"] is False,(provider,status,result)
    assert result["brainAbstained"] is True,(provider,status,result)
    assert result["guidanceSuppressedByTransport"] is False,(provider,status,result)

# A reachable provider with no streams can still receive bounded repair.
no_streams_guidance={
    "rows":[{"providerId":"coflix","strategy":"search_detail_player_terminal_traversal"}],
    "publicationAuthority":False,
    "directMutationAuthority":False,
}
result=mod.classify(health_for("coflix","no_streams"),no_streams_guidance,"coflix",residential_transport_active=False)
assert result["nextAction"]=="bounded_learning_repair",result
assert result["repairRequired"] is True,result
assert result["transportInconclusive"] is False,result
assert result["guidanceSuppressedByTransport"] is False,result

# The seven-run worst case remains a real provider repair candidate.
wookafr_health={
    "results":[{
        "canonical_id":"wookafr",
        "status":"healthy",
        "candidate_profile":{"required_fixture_categories":["movie","tv"]},
        "evidence":{"identity_verified_streams":0,"streams_playable":2},
        "tests":[],
    }]
}
wookafr_guidance={
    "rows":[{"providerId":"wookafr","strategy":"bind_catalogue_result_to_requested_identity"}],
    "publicationAuthority":False,
    "directMutationAuthority":False,
}
result=mod.classify(wookafr_health,wookafr_guidance,"wookafr",residential_transport_active=False)
assert result["nextAction"]=="bounded_learning_repair",result
assert result["repairRequired"] is True,result
assert result["transportInconclusive"] is False,result
assert result["guidanceSuppressedByTransport"] is False,result

# allwish/chillflix abstained without a guidance row; no Learning starts.
for provider,status in (("allwish","no_streams"),("chillflix","blocked")):
    result=mod.classify(health_for(provider,status),guidance,provider,residential_transport_active=False)
    assert result["nextAction"]=="transport_inconclusive_replay",(provider,status,result)
    assert result["repairRequired"] is False,(provider,status,result)
    assert result["brainAbstained"] is True,(provider,status,result)
    assert result["transportInconclusive"] is True,(provider,status,result)

# A candidate SHA without a health SHA cannot prove byte identity; keep the
# Learning gate closed (fail-closed).
no_sha_health=health_for("coflix","no_streams")
result=mod.classify(
    no_sha_health,
    no_streams_guidance,
    "coflix",
    residential_transport_active=False,
    candidate_sha="b"*64,
)
assert result["baselineCandidateMismatch"] is True,result
assert result["nextAction"]=="candidate_baseline_replay",result
assert result["repairRequired"] is False,result

# A no-request-observed failure class is transport-inconclusive even when the
# derived aggregate status string differs.
no_request_health=health_for("animekai","reachable")
no_request_health["results"][0]["evidence"]["failure_classes"]=["no_provider_request_observed"]
result=mod.classify(no_request_health,transport_guidance,"animekai",residential_transport_active=False)
assert result["nextAction"]=="transport_inconclusive_replay",result
assert result["repairRequired"] is False,result
assert result["guidanceSuppressedByTransport"] is True,result

# The wookafr recovery run observed healthy exact disabled bytes (0e418d...)
# while Learning rebuilt a different clean seed (209124...). A different
# candidate offset from the observed baseline must not receive Learning; route
# to exact-byte identity replay instead.
wookafr_health["results"][0]["sha256"]="0e418d356676d6a08f45831a330cfdac39ecb29e5ae82dd38d36d4f1eaaa871e"
result=mod.classify(
    wookafr_health,
    wookafr_guidance,
    "wookafr",
    residential_transport_active=False,
    candidate_sha="209124638d928ad290202679b42451a7fcc79cbfdba7c3eebc762be8cde9123a",
)
assert result["baselineCandidateMismatch"] is True,result
assert result["observedHealthSha256"]=="0e418d356676d6a08f45831a330cfdac39ecb29e5ae82dd38d36d4f1eaaa871e",result
assert result["learningCandidateSha256"]=="209124638d928ad290202679b42451a7fcc79cbfdba7c3eebc762be8cde9123a",result
assert result["nextAction"]=="identity_inconclusive_replay",result
assert result["repairRequired"] is False,result
assert result["brainGuidanceRows"]==1,result
assert result["guidanceSuppressedByTransport"] is False,result
assert result["guidanceSuppressedByBaselineMismatch"] is True,result
assert result["publicationAuthority"] is False and result["directMutationAuthority"] is False

# Matching baseline candidate bytes still allow bounded identity repair.
result=mod.classify(
    wookafr_health,
    wookafr_guidance,
    "wookafr",
    residential_transport_active=False,
    candidate_sha="0E418D356676D6A08F45831A330CFDAC39ECB29E5AE82DD38D36D4F1EAAA871E",
)
assert result["baselineCandidateMismatch"] is False,result
assert result["nextAction"]=="bounded_learning_repair",result
assert result["repairRequired"] is True,result
assert result["guidanceSuppressedByBaselineMismatch"] is False,result

# A non-healthy reachable baseline with mismatch cannot repair a different
# candidate either; replay/re-observe the candidate baseline first.
no_streams_health=health_for("coflix","no_streams")
no_streams_health["results"][0]["sha256"]="a"*64
result=mod.classify(
    no_streams_health,
    no_streams_guidance,
    "coflix",
    residential_transport_active=False,
    candidate_sha="b"*64,
)
assert result["baselineCandidateMismatch"] is True,result
assert result["nextAction"]=="candidate_baseline_replay",result
assert result["repairRequired"] is False,result
assert result["guidanceSuppressedByBaselineMismatch"] is True,result

# A healthy identity-complete baseline remains reactivatable from its exact
# observed bytes even when the reconstruction candidate differs.
exact_health={
    "results":[{
        "canonical_id":"demo",
        "status":"healthy",
        "sha256":"c"*64,
        "candidate_profile":{"required_fixture_categories":["movie","tv"]},
        "evidence":{"identity_verified_streams":2,"streams_playable":2},
        "tests":[
            {"fixture":{"category":"movie","title":"Movie"},"host_results":[host("match")]},
            {"fixture":{"category":"tv","title":"Series"},"host_results":[host("match")]},
        ],
    }]
}
result=mod.classify(exact_health,guidance,"demo",residential_transport_active=True,candidate_sha="d"*64)
assert result["baselineCandidateMismatch"] is True,result
assert result["currentDisabledHealthHealthy"] is True,result
assert result["nextAction"]=="exact_playback_identity_replay",result
assert result["repairRequired"] is False,result

# The real wookafr artifact returned the same HLS duration (3728.725 s) for
# Inception (movie) and Breaking Bad S01E01 (tv). Different works must never
# share one playable payload proof; this blocks reactivation and Learning.
duplicate_health={
    "results":[{
        "canonical_id":"wookafr",
        "status":"healthy",
        "sha256":"e"*64,
        "candidate_profile":{"required_fixture_categories":["movie","tv"]},
        "evidence":{"identity_verified_streams":2,"streams_playable":2},
        "tests":[
            {
                "fixture":{"category":"movie","tmdbId":"27205","label":"Inception"},
                "host_results":[{**host("match"),"media_duration_seconds":3728.725}],
            },
            {
                "fixture":{"category":"tv","tmdbId":"1396","label":"Breaking Bad S01E01"},
                "host_results":[{**host("match"),"media_duration_seconds":3728.725}],
            },
        ],
    }]
}
result=mod.classify(
    duplicate_health,
    wookafr_guidance,
    "wookafr",
    residential_transport_active=True,
    candidate_sha="e"*64,
)
assert result["crossFixtureDuplicateDuration"] is True,result
assert result["currentDisabledHealthHealthy"] is False,result
assert result["nextAction"]=="cross_fixture_payload_conflict",result
assert result["repairRequired"] is False,result
assert result["guidanceSuppressedByPayloadConflict"] is True,result
assert result["publicationAuthority"] is False and result["directMutationAuthority"] is False

# A repeat of the same fixture with the same duration is not a conflict.
same_fixture_health={"results":[{**duplicate_health["results"][0],"tests":[
    duplicate_health["results"][0]["tests"][0],
    duplicate_health["results"][0]["tests"][0],
]}]}
result=mod.classify(same_fixture_health,guidance,"wookafr",residential_transport_active=True)
assert result["crossFixtureDuplicateDuration"] is False,result

health["results"][0]["status"]="runtime_error"
try:
    mod.classify(health,guidance,"demo",residential_transport_active=False)
except RuntimeError as exc:
    assert "abstained despite deterministic runtime error" in str(exc)
else:
    raise AssertionError("runtime-error abstention was accepted")

print("disabled recovery disposition contract passed: per-lane identity required")
