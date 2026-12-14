#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts"/"build_provider_execution_plan.py"
spec=importlib.util.spec_from_file_location("provider_execution_plan",SCRIPT)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

batch={
    "sourceRunId":"run",
    "sourceTriggerSha":"sha",
    "groups":[
        {"groupId":"candidate","repairScope":"candidate-replay","providers":["candidate"],"capabilityStrategy":"direct_media"},
        {"groupId":"route","repairScope":"route-to-terminal","providers":["route"],"capabilityStrategy":"html_scraper"},
        {"groupId":"chain","repairScope":"terminal-extraction","providers":["chain"],"capabilityStrategy":"direct_media"},
        {"groupId":"transport","repairScope":"transport","providers":["network","domain"],"capabilityStrategy":"html_scraper"},
        {"groupId":"tls","repairScope":"harness-compatibility","providers":["tls"],"capabilityStrategy":"mixed_embed_resolver","transportSignature":"browser-profile-only-both-networks"},
        {"groupId":"challenge","repairScope":"harness-compatibility","providers":["challenge"],"capabilityStrategy":"html_scraper","transportSignature":"residential-exit-all-challenged"},
        {"groupId":"variant","repairScope":"variant-coverage","providers":["green"],"capabilityStrategy":"html_scraper","selectionAuthorities":["provider-census-sharded-latest.json:dynamic-variant-debt"],"dynamicVariantProviders":["green"]},
        {"groupId":"learn","repairScope":"learning","providers":["unknown"],"capabilityStrategy":"unknown","runtimeFamilySignature":"mixed-embed","causalIssueSignature":"timeout","evidenceDepthSignature":"lookup"},
    ],
}
status={
    "runId":"run",
    "triggerSha":"sha",
    "repairQueue":["candidate","route","chain","network","unknown"],
    "authorityRediscoveryQueue":["domain"],
    "providers":[
        {"provider":"network","authorityAction":"KEEP_PROVEN_SITE"},
        {"provider":"domain","authorityAction":"KEEP_DIAGNOSTIC"},
    ],
    "environmentQueue":["tls"],
    "targetedTransportBlockedQueue":["challenge"],
}
out=mod.build(batch,status,{"green"})
by={row["groupId"]:row for row in out["executions"]}
assert by["candidate"]["lane"]=="REMAT_TEST" and by["candidate"]["fallbackLane"]=="FAST_REPAIR"
assert by["route"]["lane"]=="FAST_REPAIR"
assert by["chain"]["lane"]=="FAST_REPAIR"
transport_rows=[row for row in out["executions"] if row["repairScope"]=="transport"]
network_row=next(row for row in transport_rows if row["providers"]==["network"])
domain_row=next(row for row in transport_rows if row["providers"]==["domain"])
assert network_row["lane"]=="CORE_CLIENT_LEARNING"
assert network_row["workflow"]=="provider-waf-browser-session.yml"
assert network_row["strategyBlueprint"]=="qualified_authority_transport_differential_v2"
assert network_row["mutatesProduction"] is False
assert network_row["applicationValidated"] is False
assert domain_row["lane"]=="CORE_CLIENT_LEARNING" and domain_row["authorityQualified"] is False
assert domain_row["workflow"]=="provider-waf-browser-session.yml"
assert domain_row["strategyBlueprint"]=="unresolved_authority_transport_differential_v1"
assert domain_row["fallbackLane"]=="DOMAIN_REFRESH"
assert by["tls"]["lane"]=="CORE_CLIENT_LEARNING"
assert by["tls"]["strategyBlueprint"]=="native_tls_browser_differential_v1"
assert by["tls"]["dispatchAllowed"] is True
assert by["tls"]["workflow"]=="provider-waf-browser-session.yml"
assert by["tls"]["mutatesProduction"] is False
assert by["tls"]["applicationValidated"] is False
assert by["challenge"]["strategyBlueprint"]=="persistent_challenge_session_boundary_v1"
assert by["variant"]["lane"]=="BRAIN_LEARNING"
assert by["variant"]["dispatchAllowed"] is True
assert by["variant"]["mutatesProduction"] is False
assert by["learn"]["lane"]=="BRAIN_LEARNING"
assert by["learn"]["runtimeFamilySignature"]=="mixed-embed"
assert by["learn"]["causalIssueSignature"]=="timeout"
assert by["learn"]["evidenceDepthSignature"]=="lookup"
assert out["providerCount"]==9
assert out["blockedExecutionCount"]==0

# Even when every provider still appears in the current queue, a plan from
# another census run must be entirely non-dispatchable.
stale_batch={**batch,"sourceRunId":"old-census"}
stale_output=mod.build(stale_batch,status,{"green"})
assert stale_output["sourceCensusConsistent"] is False
assert stale_output["dispatchableExecutionCount"]==0
assert stale_output["blockedExecutionCount"]==stale_output["executionCount"]
assert all(row["dispatchAllowed"] is False for row in stale_output["executions"])
assert all("stale batch/census provenance" in row["blocker"] for row in stale_output["executions"])
missing_run_output=mod.build({**batch,"sourceRunId":""},status,{"green"})
assert missing_run_output["dispatchableExecutionCount"]==0
wrong_sha_output=mod.build({**batch,"sourceTriggerSha":"old-sha"},status,{"green"})
assert wrong_sha_output["sourceCensusConsistent"] is False
assert wrong_sha_output["dispatchableExecutionCount"]==0
missing_sha_output=mod.build({**batch,"sourceTriggerSha":""},status,{"green"})
assert missing_sha_output["dispatchableExecutionCount"]==0
missing_census_sha_output=mod.build(batch,{**status,"triggerSha":""},{"green"})
assert missing_census_sha_output["dispatchableExecutionCount"]==0
assert mod.build(batch,status,{"green"})["sourceCensusConsistent"] is True

# A stale/mismatched batch may never auto-dispatch.
bad_status={**status,"repairQueue":["route","chain","network","unknown"]}
bad=mod.build(batch,bad_status,{"green"})
candidate=next(row for row in bad["executions"] if row["groupId"]=="candidate")
assert candidate["dispatchAllowed"] is False
assert candidate["queueMismatchProviders"]==["candidate"]
no_dynamic=mod.build(batch,status,set())
variant=next(row for row in no_dynamic["executions"] if row["groupId"]=="variant")
assert variant["dispatchAllowed"] is False
assert variant["queueMismatchProviders"]==["green"]

refined={
    "sourceRunId":"run",
    "sourceTriggerSha":"sha",
    "groups":[
        {**row,"groupId":str(row["groupId"])+"#r1"}
        for row in batch["groups"]
    ],
}
selected,source_name=mod.select_batch_plan(batch,refined,status,{"green"})
assert source_name=="sharded-refined"
assert mod.plan_providers(selected)==mod.plan_providers(batch)

stale={**refined,"sourceRunId":"old"}
selected,source_name=mod.select_batch_plan(batch,stale,status,{"green"})
assert selected is batch and source_name=="canonical-stale-refined"

# A refined plan with the same run id and provider partition but stale or
# missing source bytes must never become execution authority.
for forged in (
    {**refined,"sourceTriggerSha":"old-sha"},
    {**refined,"sourceTriggerSha":""},
    {**refined,"sourceTriggerSha":None},
):
    selected,source_name=mod.select_batch_plan(batch,forged,status,{"green"})
    assert selected is batch and source_name=="canonical-stale-refined"
selected,source_name=mod.select_batch_plan(batch,refined,{**status,"triggerSha":"different"},{"green"})
assert selected is batch and source_name=="canonical-stale-refined"
selected,source_name=mod.select_batch_plan(batch,refined,{**status,"runId":"different"},{"green"})
assert selected is batch and source_name=="canonical-stale-refined"
selected,source_name=mod.select_batch_plan({**batch,"sourceTriggerSha":""},refined,status,{"green"})
assert selected.get("sourceTriggerSha")=="" and source_name=="canonical-stale-refined"

missing={**refined,"groups":refined["groups"][:-1]}
selected,source_name=mod.select_batch_plan(batch,missing,status,{"green"})
assert selected is batch and source_name=="canonical-refined-provider-mismatch"

source=SCRIPT.read_text(encoding="utf-8")
for required in (
    "causal-owner-router",
    "deepest-current-proof-owns-lane",
    "CORE_CLIENT_LEARNING",
    "REMAT_TEST",
    "FAST_REPAIR",
    "DOMAIN_REFRESH",
    "BRAIN_LEARNING",
    "variant-coverage",
    "provider-census-sharded-latest.json",
    "sharded-refined",
    "targetedTransportBlockedQueue",
):
    assert required in source,required

# Automatically selected exhausted Fast debt must be routed to Learning before
# Autopilot turns its plan into explicit workflow_dispatch target_providers.
# Other siblings in the same family still execute their Fast proof.
negative_attempt={
    "runId":"49367690653","sourceCensusRunId":"49363655812",
    "acceptedRepairCount":0,"candidateProviders":[],"validatedProviders":[],
    "selectedProviders":["route","chain"],
    "deferredToLearningSlotProviders":["route"],
    "noProgressReason":"experiment_variants_exhausted",
}
exhausted_status={**status,"lastRepairAttempt":negative_attempt,
                  "mediaEvidence":{"mediaPositiveFreshProviders":[]}}
deferred=mod.build(batch,exhausted_status,{"green"})
debt_row=next(row for row in deferred["executions"] if "route" in row["providers"])
chain_row=next(row for row in deferred["executions"] if "chain" in row["providers"])
assert debt_row["lane"]=="BRAIN_LEARNING" and debt_row["fastExhaustedLearningDebt"] is True
assert debt_row["dispatchAllowed"] is True and debt_row["mutatesProduction"] is False
assert "#fast-exhausted-learning" in debt_row["groupId"]
assert chain_row["lane"]=="FAST_REPAIR" and chain_row["dispatchAllowed"] is True
assert deferred["providerCount"]==out["providerCount"]
assert deferred["blockedExecutionCount"]==0
assert all("route" not in row["providers"] for row in deferred["executions"]
           if row["lane"]=="FAST_REPAIR")
assert mod.build(batch,{**exhausted_status,
    "mediaEvidence":{"mediaPositiveFreshProviders":["route"]}},{"green"})["providersByLane"]["FAST_REPAIR"] == ["chain","route"]
for invalid in ({"acceptedRepairCount":1},
                {"candidateProviders":["route"]},
                {"deferredToLearningSlotProviders":["outside"]},
                {"runId":"unknown"}):
    attempt={**negative_attempt,**invalid}
    restored=mod.build(batch,{**exhausted_status,"lastRepairAttempt":attempt},{"green"})
    assert "route" in restored["providersByLane"]["FAST_REPAIR"],invalid

print("provider causal execution router contract passed")


# A stale batch that contains a disabled identity must not auto-dispatch,
# even when its old queue and dynamic observations still claim eligibility.
off_status={**status,"lifecycleDisabledQueue":["candidate"],"providers":[*status["providers"],{"provider":"green","status":"DISABLED"}]}
off=mod.build(batch,off_status,{"green"})
off_groups={row["groupId"]:row for row in off["executions"]}
assert off_groups["candidate"]["dispatchAllowed"] is False
assert off_groups["variant"]["dispatchAllowed"] is False
assert off_groups["learn"]["dispatchAllowed"] is True
print("Disabled lifecycle cannot escape causal routing")
