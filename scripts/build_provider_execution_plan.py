#!/usr/bin/env python3
"""Compile the causal census/batch plan into machine-owned execution lanes.

This is the control-plane router above individual repair scripts. It does not
mutate providers or dispatch workflows itself. It decides which subsystem owns
each unresolved causal class and records the safe fallback if that lane fails.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
from brain_exhausted_learning_debt import exhausted_learning_debt
from provider_blocker_taxonomy import BLOCKER_CLASSES, BLOCKER_HANDLERS, blocker_provider_ids
BATCH=ROOT/"automation/provider-repair-batch-plan-latest.json"
REFINED=ROOT/"automation/provider-repair-batch-refined-latest.json"
STATUS=ROOT/"automation/provider-census-status.json"
SHARDED=ROOT/"automation/provider-census-sharded-latest.json"
OUTPUT=ROOT/"automation/provider-execution-plan-latest.json"
DYNAMIC_VARIANT_GAP_STATES={"announced-not-explored","explored-not-resolved","returned-subset","quality-gap"}
QUALIFIED_TRANSPORT_AUTHORITY_ACTIONS={
    "KEEP_BACKEND","KEEP_ROUTE_AUTHORITY","KEEP_DIRECT",
    "KEEP_LIVE_CANDIDATE","KEEP_PROVEN_SITE","KEEP_LKG_COMBO",
}


def load(path:Path)->dict[str,Any]:
    value=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value,dict):
        raise ValueError(f"{path} must contain an object")
    return value


def cid(value:Any)->str:
    return str(value or "").strip().casefold().replace("_","-")

def dynamic_variant_providers(payload:dict[str,Any] | None)->set[str]:
    providers:set[str]=set()
    if not isinstance(payload,dict):
        return providers
    for row in payload.get("rows") or []:
        if not isinstance(row,dict):
            continue
        provider=cid(row.get("provider_id"))
        if not provider:
            continue
        try:
            announced=max(0,int(row.get("announced_variant_candidates") or 0))
            returned=max(0,int(row.get("streams_returned") or row.get("raw") or 0))
        except (TypeError,ValueError):
            continue
        state=str(row.get("variant_fanout_state") or "").strip().casefold()
        if announced>=2 and (state in DYNAMIC_VARIANT_GAP_STATES or returned<announced):
            providers.add(provider)
    return providers

def plan_providers(plan:dict[str,Any])->set[str]:
    return {
        str(provider).strip().casefold()
        for group in plan.get("groups") or []
        if isinstance(group,dict)
        for provider in group.get("providers") or []
        if str(provider).strip()
    }


def select_batch_plan(
    base:dict[str,Any],
    refined:dict[str,Any] | None,
    status:dict[str,Any],
    dynamic_repair:set[str] | None=None,
)->tuple[dict[str,Any],str]:
    """Use sharded refinement only when it is an exact current-census partition."""
    if not isinstance(refined,dict) or not refined.get("groups"):
        return base,"canonical"
    base_run=str(base.get("sourceRunId") or "")
    refined_run=str(refined.get("sourceRunId") or refined.get("sourcePlanRunId") or "")
    if not base_run or refined_run!=base_run:
        return base,"canonical-stale-refined"
    # A matching run id and provider set do not authenticate the refined
    # partition: all three plans must agree on the exact census source bytes.
    base_sha=str(base.get("sourceTriggerSha") or "").strip().casefold()
    refined_sha=str(refined.get("sourceTriggerSha") or "").strip().casefold()
    census_run=str(status.get("runId") or "").strip()
    census_sha=str(status.get("triggerSha") or "").strip().casefold()
    if (
        not census_run or base_run!=census_run
        or not base_sha or not refined_sha or not census_sha
        or base_sha!=refined_sha or base_sha!=census_sha
    ):
        return base,"canonical-stale-refined"
    base_providers=plan_providers(base)
    refined_providers=plan_providers(refined)
    if not base_providers or refined_providers!=base_providers:
        return base,"canonical-refined-provider-mismatch"
    current={
        str(value).strip().casefold()
        for value in [
            *(status.get("repairQueue") or []),
            *(status.get("authorityRediscoveryQueue") or []),
            *(status.get("environmentQueue") or []),
            *(status.get("targetedTransportBlockedQueue") or []),
            *blocker_provider_ids(status),
        ]
        if str(value).strip()
    }
    current.update(cid(value) for value in (dynamic_repair or set()) if cid(value))
    if not refined_providers.issubset(current):
        return base,"canonical-refined-queue-mismatch"
    return refined,"sharded-refined"


def lane_for(group:dict[str,Any], *, authority_qualified:bool=False)->dict[str,Any]:
    scope=str(group.get("repairScope") or "learning")
    transport=str(group.get("transportSignature") or "not-applicable")

    if scope in BLOCKER_HANDLERS:
        blocker_class=str(group.get("blockerClass") or BLOCKER_HANDLERS.get(scope) or "")
        meta=BLOCKER_CLASSES.get(blocker_class) or {}
        return {
            "owner":"BRAIN_LEARNING",
            "lane":"BRAIN_LEARNING",
            "workflow":"brain-learning-lab.yml",
            "dispatchAllowed":True,
            "mutatesProduction":False,
            "fallbackLane":None,
            "strategyBlueprint":meta.get("strategy") or (scope.replace("-","_")+"_v1"),
            "blockerClass":blocker_class,
            "blockerHandler":scope,
            "decision":(
                f"{meta.get('label', scope)} blocker routed to {scope}: {meta.get('action', 'handle the measured blocker in the Brain handler')}; "
                "keep identity, playback and publication gates unchanged"
            ),
            "applicationValidated":False,
            "applicationBlocker":"blocker handling does not waive identity, media or publication proof gates",
        }
    if scope=="mixed-lane-learning":
        return {
            "owner":"BRAIN_LEARNING",
            "lane":"BRAIN_LEARNING",
            "workflow":"brain-learning-lab.yml",
            "dispatchAllowed":True,
            "mutatesProduction":False,
            "fallbackLane":None,
            "decision":"fresh media-positive lanes are protected; isolate missing categories by evidence and require strict official-native/source identity proof before any provider-wide candidate mutation",
            "applicationBlocker":"do not rewrite current playable lanes while repairing other categories",
        }
    if scope=="variant-coverage":
        return {
            "owner":"BRAIN_LEARNING",
            "lane":"BRAIN_LEARNING",
            "workflow":"brain-learning-lab.yml",
            "dispatchAllowed":True,
            "mutatesProduction":False,
            "fallbackLane":None,
            "decision":"current playable health does not cancel execution-proven variant debt; learn a bounded completeness strategy and require ordinary materialization/playback/non-regression gates before publication",
        }
    if scope=="candidate-replay":
        return {
            "owner":"PROVIDER_BYTES",
            "lane":"REMAT_TEST",
            "workflow":"provider-remat-test.yml",
            "dispatchAllowed":True,
            "mutatesProduction":False,
            "fallbackLane":"FAST_REPAIR",
            "decision":"prove whether current structured DATA already rebuilds a better candidate before inventing new repair",
        }
    if scope in {"route-to-terminal","terminal-extraction","missing-lanes"}:
        return {
            "owner":"PROVIDER_REPAIR",
            "lane":"FAST_REPAIR",
            "workflow":"provider-fast-repair.yml",
            "dispatchAllowed":True,
            "mutatesProduction":"validated-candidate-only",
            "fallbackLane":"BRAIN_LEARNING",
            "decision":"repair only at/after the deepest current semantic proof",
        }
    if scope=="transport":
        return {
            "owner":"CORE_CLIENT_TRANSPORT",
            "lane":"CORE_CLIENT_LEARNING",
            "workflow":"provider-waf-browser-session.yml",
            "dispatchAllowed":True,
            "mutatesProduction":False,
            "fallbackLane":"BRAIN_LEARNING" if authority_qualified else "DOMAIN_REFRESH",
            "strategyBlueprint":(
                "qualified_authority_transport_differential_v2"
                if authority_qualified
                else "unresolved_authority_transport_differential_v1"
            ),
            "decision":(
                "address/backend authority is already qualified; reproduce browser/direct/TV-OkHttp/Desktop-OkHttp/residential transport before any provider mutation"
                if authority_qualified
                else "address authority is unresolved; reproduce browser/direct/TV-OkHttp/Desktop-OkHttp/residential transport first and refresh Domain only if the differential proves address/backend ownership"
            ),
            "applicationValidated":False,
            "applicationBlocker":"transport evidence may reclassify ownership; provider/Core/Domain publication still requires ordinary current-byte validation",
        }
    if scope=="harness-compatibility":
        strategy={
            "browser-profile-only":"browser_session_transport_bridge_v1",
            "browser-profile-only-both-networks":"native_tls_browser_differential_v1",
            "residential-exit-all-challenged":"persistent_challenge_session_boundary_v1",
        }.get(transport,"harness_transport_differential_v1")
        return {
            "owner":"CORE_CLIENT_TRANSPORT",
            "lane":"CORE_CLIENT_LEARNING",
            "workflow":"provider-waf-browser-session.yml",
            "dispatchAllowed":True,
            "mutatesProduction":False,
            "fallbackLane":"BRAIN_ARCHITECTURE_LEARNING",
            "strategyBlueprint":strategy,
            "decision":"run targeted browser/direct/OkHttp/residential transport differential first; keep provider mutation forbidden and escalate persistent client/harness gaps to architecture Learning",
            "applicationValidated":False,
            "applicationBlocker":"evidence collection is autonomous; Core/client production mutation still requires a validated native-Lab application contract",
        }
    return {
        "owner":"BRAIN_LEARNING",
        "lane":"BRAIN_LEARNING",
        "workflow":"brain-learning-lab.yml",
        "dispatchAllowed":True,
        "mutatesProduction":False,
        "fallbackLane":None,
        "decision":"no safe deterministic repair lane remains; learn a new bounded strategy",
    }


def build(batch:dict[str,Any],status:dict[str,Any],dynamic_repair:set[str] | None=None)->dict[str,Any]:
    # A queue overlap is not proof that an old plan belongs to current provider
    # bytes. Never dispatch any lane from a different (or missing) census run.
    source_run=str(batch.get("sourceRunId") or "").strip()
    census_run=str(status.get("runId") or "").strip()
    source_sha=str(batch.get("sourceTriggerSha") or "").strip().casefold()
    census_sha=str(status.get("triggerSha") or "").strip().casefold()
    # A run-id match alone is insufficient: a regenerated or manually edited
    # plan must also retain the exact source-byte census provenance.
    stale_batch=(
        not source_run or not census_run or source_run!=census_run
        or not source_sha or not census_sha or source_sha!=census_sha
    )
    current_repair={str(x).strip().casefold() for x in status.get("repairQueue") or [] if str(x).strip()}
    current_dynamic={cid(x) for x in (dynamic_repair or set()) if cid(x)}
    current_environment={
        str(x).strip().casefold()
        for x in [
            *(status.get("environmentQueue") or []),
            *(status.get("targetedTransportBlockedQueue") or []),
        ]
        if str(x).strip()
    }
    current_authority={str(x).strip().casefold() for x in status.get("authorityRediscoveryQueue") or [] if str(x).strip()}
    current_blockers={cid(x) for x in blocker_provider_ids(status)}
    executions=[]
    provider_owner:dict[str,str]={}
    status_rows={cid(row.get("provider")):row for row in status.get("providers") or [] if isinstance(row,dict) and cid(row.get("provider"))}
    # Even a persisted plan with matching census provenance may retain an off identity.
    disabled={cid(value) for value in status.get("lifecycleDisabledQueue") or [] if cid(value)}
    disabled.update(pid for pid,row in status_rows.items() if str(row.get("status") or "").strip().casefold()=="disabled")
    current_repair-=disabled
    current_environment-=disabled
    current_authority-=disabled
    current_dynamic-=disabled
    current_blockers-=disabled
    for group in batch.get("groups") or []:
        if not isinstance(group,dict):
            continue
        providers=sorted({str(x).strip().casefold() for x in group.get("providers") or [] if str(x).strip()})
        if not providers:
            continue
        partitions:list[tuple[list[str],bool,str]]=[(providers,False,"")]
        scope=str(group.get("repairScope") or "")
        if scope=="transport":
            qualified=[p for p in providers if str((status_rows.get(p) or {}).get("authorityAction") or "") in QUALIFIED_TRANSPORT_AUTHORITY_ACTIONS]
            qualified_set=set(qualified)
            unresolved=[p for p in providers if p not in qualified_set]
            partitions=[]
            if unresolved: partitions.append((unresolved,False,""))
            if qualified: partitions.append((qualified,True,""))
        elif scope in {"route-to-terminal","terminal-extraction","missing-lanes"}:
            # Autopilot dispatches its automatically selected FAST cohort as an
            # explicit target_providers argument. Deferring only inside the Fast
            # runner therefore cannot prevent unchanged failed automatic runs.
            # Route exactly attested zero-gain debt to Learning *before* dispatch.
            exhausted=set(providers) & exhausted_learning_debt(status)
            if exhausted:
                partitions=[]
                viable=sorted(set(providers)-exhausted)
                if viable: partitions.append((viable,False,""))
                partitions.append((sorted(exhausted),False,"fast-exhausted-learning"))
        for partition_providers,authority_qualified,deferred_reason in partitions:
            route=lane_for(group,authority_qualified=authority_qualified)
            group_id=str(group.get("groupId") or "")
            if deferred_reason=="fast-exhausted-learning":
                route=lane_for({"repairScope":"learning"})
                route["decision"]="executed zero-gain Fast exhausted; a new causal Learning strategy or fresh source media proof is required before automatic Fast redispatch"
                route["applicationBlocker"]="no unchanged Fast rerun or provider mutation; persistent negative methods remain binding"
                group_id += "#fast-exhausted-learning"
            elif len(partitions)>1 and scope=="transport":
                group_id += "#authority-qualified" if authority_qualified else "#domain-unresolved"
            row={
                "groupId":group_id,
                "repairScope":str(group.get("repairScope") or ""),
                "providers":partition_providers,
                "providerCount":len(partition_providers),
                "capabilityStrategy":str(group.get("capabilityStrategy") or ""),
                "runtimeFamilySignature":str(group.get("runtimeFamilySignature") or "not-applicable"),
                "causalIssueSignature":str(group.get("causalIssueSignature") or "not-applicable"),
                "evidenceDepthSignature":str(group.get("evidenceDepthSignature") or "not-applicable"),
                "transportSignature":str(group.get("transportSignature") or "not-applicable"),
                "selectionAuthorities":group.get("selectionAuthorities") or [],
                "dynamicVariantProviders":group.get("dynamicVariantProviders") or [],
                "authorityQualified":authority_qualified,
                "fastExhaustedLearningDebt":deferred_reason=="fast-exhausted-learning",
                "blockerClass":str(group.get("blockerClass") or route.get("blockerClass") or ""),
                "blockerHandler":str(group.get("blockerHandler") or route.get("blockerHandler") or ""),
                **route,
            }
            if row["lane"]=="DOMAIN_REFRESH":
                unexpected=[p for p in partition_providers if p not in current_authority]
            elif row["lane"]=="CORE_CLIENT_LEARNING":
                unexpected=[
                    p for p in partition_providers
                    if p not in current_environment
                    and p not in current_repair
                    and p not in current_authority
                ]
            elif row["repairScope"]=="variant-coverage":
                unexpected=[p for p in partition_providers if p not in current_dynamic]
            elif row["lane"]=="BRAIN_LEARNING":
                # Read-only Brain diagnosis may consume current authority-
                # rediscovery or classified-blocker debt; authority still gates
                # publication/mutation.
                unexpected=[
                    p for p in partition_providers
                    if p not in current_repair and p not in current_authority
                    and p not in current_blockers
                ]
            else:
                unexpected=[p for p in partition_providers if p not in current_repair]
            row["queueConsistent"]=not unexpected
            row["queueMismatchProviders"]=unexpected
            if unexpected:
                row["dispatchAllowed"]=False
                row["blocker"]="batch/census queue mismatch; rebuild Retest before dispatch"
            if stale_batch:
                row["dispatchAllowed"]=False
                row["blocker"]="stale batch/census provenance; regenerate execution plan"
            for provider in partition_providers:
                existing=provider_owner.get(provider)
                if existing and existing!=row["lane"]:
                    raise ValueError(f"{provider}: multiple causal owners {existing} / {row['lane']}")
                provider_owner[provider]=row["lane"]
            executions.append(row)

    priority={
        "DOMAIN_REFRESH":0,
        "REMAT_TEST":1,
        "FAST_REPAIR":2,
        "CORE_CLIENT_LEARNING":3,
        "BRAIN_LEARNING":4,
    }
    executions.sort(key=lambda row:(priority.get(str(row.get("lane")),99),str(row.get("groupId"))))
    executable=[row for row in executions if row.get("dispatchAllowed") is True]
    blocked=[row for row in executions if row.get("dispatchAllowed") is not True]
    return {
        "schemaVersion":1,
        "sourceCensusRunId":status.get("runId"),
        "sourceCensusSha":status.get("triggerSha"),
        "sourceBatchRunId":batch.get("sourceRunId"),
        "sourceCensusConsistent":not stale_batch,
        "executionModel":{
            "controlPlane":"causal-owner-router",
            "rule":"deepest-current-proof-owns-lane",
            "providerMutation":"only-provider-repair-lane-after-current-proof",
            "memory":"prior-only; current census remains authority",
            "automaticCoreMutation":False,
        },
        "providerCount":len(provider_owner),
        "executionCount":len(executions),
        "dispatchableExecutionCount":len(executable),
        "blockedExecutionCount":len(blocked),
        "providersByLane":{
            lane:sorted(p for p,owner in provider_owner.items() if owner==lane)
            for lane in sorted(set(provider_owner.values()))
        },
        "executions":executions,
        "blockedExecutions":[row["groupId"] for row in blocked],
    }


def main()->int:
    ap=argparse.ArgumentParser()
    ap.add_argument("--batch-plan",type=Path,default=BATCH)
    ap.add_argument("--refined-plan",type=Path,default=REFINED)
    ap.add_argument("--status",type=Path,default=STATUS)
    ap.add_argument("--sharded-census",type=Path,default=SHARDED)
    ap.add_argument("--output",type=Path,default=OUTPUT)
    args=ap.parse_args()
    status=load(args.status)
    base=load(args.batch_plan)
    refined=load(args.refined_plan) if args.refined_plan.is_file() else None
    sharded=load(args.sharded_census) if args.sharded_census.is_file() else {}
    dynamic_repair=dynamic_variant_providers(sharded)
    selected,plan_source=select_batch_plan(base,refined,status,dynamic_repair)
    payload=build(selected,status,dynamic_repair)
    payload["batchPlanSource"]=plan_source
    output=args.output if args.output.is_absolute() else ROOT/args.output
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(
        "FIELD_PROVIDER_EXECUTION_PLAN "
        f"providers={payload['providerCount']} executions={payload['executionCount']} "
        f"dispatchable={payload['dispatchableExecutionCount']} blocked={payload['blockedExecutionCount']} "
        f"plan_source={payload['batchPlanSource']}"
    )
    return 0


if __name__=="__main__":
    raise SystemExit(main())
