#!/usr/bin/env python3
"""Real-family shape: one generated candidate crosses player and script frontiers.

2016-12-08 source-pinned official Learning 48189603779 (Frenchstream) and
48189619317 (Neobam) supplied exact executed, sanitized CPU evidence.
These fixtures encode only safe counts/enums, never signed URLs or playback.
"""
import copy
import importlib.util
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
spec=importlib.util.spec_from_file_location("brain_cross_stage_causal",
    ROOT/"scripts/brain_causal_followup.py")
mod=importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(mod)

def executed_script(provider,previous,rank,request_count,script_count,script_resources):
    return {
        "providerId":provider, "profile":"external_player_script_request_bootstrap_v1",
        "failureClass":"media_extraction_gap",
        "parentArtifactSha256":"a"*64,
        "executionObserved":True,
        "causalExerciseObserved":True,
        "lastOutcome":"exploration_progress_nonpublishable",
        "lastSeenAt":"2026-12-09T00:00:00Z",
        "lastExecutionEvidence":{
            "identityContradictionsBefore":0,
            "identityContradictionsAfter":0,
        },
        "networkExecutionSummary":{
            "deepestStage":"player","providerRequestCount":request_count,
            "successfulProviderRequestCount":request_count-1,
            "successfulPlayerResponseCount":4,
            "responseKinds":["html"],"playerScriptResourceCount":script_resources,
            "playerScriptResourceOrigins":["cross_origin","same_origin"],
            "playerScriptResourceLocations":["src_attribute"],
            "externalScriptBootstrapRequestCount":script_count,
            "externalScriptBootstrapStatusBuckets":{"2xx":script_count,"4xx":0},
            "externalScriptBootstrapResponseKinds":["html"],
            "playerContinuationRequestCount":0,
        },
        "networkExecutionDelta":{
            "parentDeepestStage":previous,
            "candidateDeepestStage":"player",
            "stageAdvanced":True,"stageRankDelta":rank,
            "externalScriptBootstrapRequestDelta":script_count,
            "playerContinuationRequestDelta":0,
        },
    }

families=[
    ("frenchstream","search",3,42,3,12),
    ("neobam","content_lookup",2,40,7,4),
]
for provider,previous,rank,request_count,script_count,script_resources in families:
    entry=executed_script(provider,previous,rank,request_count,script_count,script_resources)
    inline_import=copy.deepcopy(entry)
    inline_import["networkExecutionSummary"]["playerScriptResourceLocations"]=["inline_import"]
    inline_decision=mod.player_response_followup([inline_import],provider)
    assert inline_decision and inline_decision["profile"]=="player_response_continuation_v1",inline_decision
    assert inline_decision["proofAuthority"] is False
    decision=mod.player_response_followup([entry],provider)
    assert decision is not None,provider
    assert decision["profile"]=="player_response_continuation_v1",decision
    assert decision["sourceProfile"]=="external_player_script_request_bootstrap_v1"
    assert decision["reason"]=="external_player_script_http_2xx_without_executed_continuation"
    assert decision["externalScriptBootstrapTwoXxCount"]==script_count
    assert decision["playerContinuationRequestCount"]==0
    assert decision["proofAuthority"] is False
    assert decision["publicationAuthority"] is False
    assert "http://" not in repr(decision) and "https://" not in repr(decision)
    for name,change in [
        ("unknown-source-stage",lambda e:e["networkExecutionDelta"].update(parentDeepestStage="unknown")),
        ("stage-not-advanced",lambda e:e["networkExecutionDelta"].update(stageAdvanced=False)),
        ("invalid-stage-rank",lambda e:e["networkExecutionDelta"].update(stageRankDelta=0)),
        ("boolean-stage-rank",lambda e:e["networkExecutionDelta"].update(stageRankDelta=True)),
        ("no-script-response",lambda e:e["networkExecutionSummary"]["externalScriptBootstrapStatusBuckets"].update({"2xx":0})),
        ("no-script-request",lambda e:e["networkExecutionSummary"].update(externalScriptBootstrapRequestCount=0)),
        ("no-script-delta",lambda e:e["networkExecutionDelta"].update(externalScriptBootstrapRequestDelta=0)),
        ("no-script-response-kind",lambda e:e["networkExecutionSummary"].update(externalScriptBootstrapResponseKinds=[])),
        ("inappropriate-media-kind",lambda e:e["networkExecutionSummary"].update(externalScriptBootstrapResponseKinds=["media"])),
        ("no-same-origin",lambda e:e["networkExecutionSummary"].update(playerScriptResourceOrigins=["cross_origin"])),
        ("no-src-attribute",lambda e:e["networkExecutionSummary"].update(playerScriptResourceLocations=[])),
        ("player-unobserved",lambda e:e["networkExecutionSummary"].update(successfulPlayerResponseCount=0)),
        ("identity-contradiction",lambda e:e["lastExecutionEvidence"].update(identityContradictionsAfter=1)),
        ("unexecuted",lambda e:e.update(executionObserved=False)),
        ("causal-not-exercised",lambda e:e.update(causalExerciseObserved=False)),
        ("wrong-parent",lambda e:e.update(parentArtifactSha256="")),
        ("already-continued",lambda e:e["networkExecutionSummary"].update(playerContinuationRequestCount=1)),
    ]:
        invalid=copy.deepcopy(entry)
        change(invalid)
        choice=mod.player_response_followup([invalid],provider)
        assert not choice or choice["profile"]!="player_response_continuation_v1",(provider,name,choice)
    assert mod.player_response_followup([entry],"unrelated-provider") is None
    consumed={
        **entry,"profile":"player_response_continuation_v1",
        "lastSeenAt":"2026-12-09T01:00:00Z",
    }
    choice=mod.player_response_followup([entry,consumed],provider)
    assert not choice or choice["profile"]!="player_response_continuation_v1",(provider,choice)
    # A same-stage player plus impossible stageAdvanced is still excluded.
    invalid=copy.deepcopy(entry)
    invalid["networkExecutionDelta"]["parentDeepestStage"]="player"
    assert mod.player_response_followup([invalid],provider) is None
inline_only=executed_script("inline-origin","episode",2,20,0,4)
inline_only["profile"]="search_contract_inference_v1"
inline_only["failureClass"]="chain_terminal_gap"
inline_only["networkExecutionSummary"].update({
    "statusBuckets":{"2xx":19,"4xx":0},"networkFailureCount":0,
    "playerResponseKinds":["html"],"playerScriptResourceLocations":["inline_import"],
})
inline_only["networkExecutionDelta"].update({
    "providerRequestDelta":15,"successfulProviderRequestDelta":14,
    "statusBucketDelta":{"2xx":14,"4xx":0},"playerScriptResourceDelta":4,
})
choice=mod.player_response_followup([inline_only],"inline-origin")
assert choice and choice["profile"]=="external_player_script_request_bootstrap_v1",choice
assert choice["proofAuthority"] is False and choice["publicationAuthority"] is False
# Source-bound contradiction from live 67movies (run 49268431214):
# 256 global script sightings, but 36 *actually selected* native reader HTMLs
# have zero external script candidates. The global aggregate must not
# authorize a new external-script child. This is planning, not playback proof.
misattributed=copy.deepcopy(inline_only)
misattributed["networkExecutionSummary"].update({
    "playerScriptResourceCount":256,
    "playerObservedReaderHtmlSelectedCount":36,
    "playerObservedReaderScriptCandidatesCount":0,
    "playerObservedReaderScriptEmptyCount":36,
})
misattributed["networkExecutionDelta"]["playerScriptResourceDelta"]=256
blocked=mod.player_response_followup([misattributed],"inline-origin")
assert blocked and blocked["profile"]=="document_request_contract_mining_v2",blocked
# A positive candidate from the exact selected reader HTML authorizes a
# strategy hypothesis (never a repair or content-identity assertion).
source_bound=copy.deepcopy(misattributed)
source_bound["networkExecutionSummary"]["playerObservedReaderScriptCandidatesCount"]=2
source_bound["networkExecutionSummary"]["playerObservedReaderScriptEmptyCount"]=34
allowed=mod.player_response_followup([source_bound],"inline-origin")
assert allowed and allowed["profile"]=="external_player_script_request_bootstrap_v1",allowed
assert allowed["playerObservedReaderHtmlSelectedCount"]==36,allowed
assert allowed["playerObservedReaderScriptCandidatesCount"]==2,allowed
assert "https://" not in repr(allowed) and allowed["publicationAuthority"] is False
# Do not synthesize source proof from booleans. A noninteger candidate
# counter must fail closed under the canonical telemetry sanitizer.
poisoned=copy.deepcopy(misattributed)
poisoned["networkExecutionSummary"]["playerObservedReaderScriptCandidatesCount"]=True
denied=mod.player_response_followup([poisoned],"inline-origin")
assert denied and denied["profile"]=="document_request_contract_mining_v2",denied
for locations,origins in (([],["same_origin"]),(["inline_import"],["cross_origin"])):
    invalid=copy.deepcopy(inline_only)
    invalid["networkExecutionSummary"]["playerScriptResourceLocations"]=locations
    invalid["networkExecutionSummary"]["playerScriptResourceOrigins"]=origins
    disallowed=mod.player_response_followup([invalid],"inline-origin")
    assert not disallowed or disallowed["profile"]!="external_player_script_request_bootstrap_v1",disallowed
print("BRAIN_CROSS_STAGE_SCRIPT_CONTINUATION_OK real_family_shapes=2 "
      "poisoned_controls=37 source_scoped=true reader_global_false_positive_rejected=true no_url_leak=true "
      "playback_certified=false provider_repairs=0")


# Exact-parent causal retirement: the selected reader's newer negative
# supersedes an older *aggregate* src signal only for this signature.
# No source URL, client playback, or acceptance claim is involved.
older=copy.deepcopy(inline_only)
older["signature"]="fixture-signature"
older["lastSeenAt"]="2026-12-09T00:00:00Z"
newer=copy.deepcopy(older)
newer.update({
    "profile":"external_player_script_request_bootstrap_v1",
    "lastSeenAt":"2026-12-09T01:00:00Z",
    "lastOutcome":"executed_inconclusive",
    "causalExerciseObserved":False,
})
newer["networkExecutionSummary"].update({
    "playerObservedReaderHtmlSelectedCount":1,
    "playerObservedReaderScriptCandidatesCount":0,
    "externalScriptBootstrapRequestCount":0,
    "playerExternalScriptTagsSeenCount":9,
    "playerExternalScriptSrcMissingCount":9,
    "playerExternalScriptSrcSeenCount":0,
    "playerExternalScriptFetchAttemptedCount":0,
})
assert mod.player_response_followup([older],"inline-origin")["profile"]=="external_player_script_request_bootstrap_v1"
retired=mod.player_response_followup([older,newer],"inline-origin")
assert retired and retired["profile"]=="document_request_contract_mining_v2",retired
assert retired["proofAuthority"] is False and retired["publicationAuthority"] is False
for changed in (
    {"parentArtifactSha256":"b"*64},
    {"signature":"different-episode-signature"},
    {"lastSeenAt":"2026-12-08T23:00:00Z"},
    {"executionObserved":False},
    {"causalExerciseObserved":True},
    {"lastOutcome":"not_generated"},
):
    unrelated=copy.deepcopy(newer)
    unrelated.update(changed)
    choice=mod.player_response_followup([older,unrelated],"inline-origin")
    assert choice and choice["profile"]=="external_player_script_request_bootstrap_v1",(changed,choice)
for malicious in (True, "0", None):
    untrusted=copy.deepcopy(newer)
    untrusted["networkExecutionSummary"]["playerObservedReaderScriptCandidatesCount"]=malicious
    untrusted["networkExecutionSummary"]["playerExternalScriptTagsSeenCount"]=0
    choice=mod.player_response_followup([older,untrusted],"inline-origin")
    assert choice and choice["profile"]=="external_player_script_request_bootstrap_v1",(malicious,choice)
print("BRAIN_EXACT_READER_SCRIPT_RETIREMENT_OK scoped_signature=true historical_pivot_retired=true media_proof=false")
