#!/usr/bin/env python3
"""Build a scalable repair queue grouped by failure signature and provider family."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
from provider_blocker_taxonomy import ACTIONABLE_BLOCKER_CLASSES, BLOCKER_CLASSES, normalize_blocker_class
STATUS=ROOT/"automation/provider-census-status.json"
SHARDED=ROOT/"automation/provider-census-sharded-latest.json"
OVERRIDES=ROOT/"provider-overrides.json"
MANIFEST=ROOT/"manifest.json"
VF_MANIFEST=ROOT/"vf/manifest.json"
OUTPUT=ROOT/"automation/provider-repair-batch-plan.json"
DYNAMIC_VARIANT_GAP_STATES={"announced-not-explored","explored-not-resolved","returned-subset","quality-gap"}

def read_current_byte_decoder_witnesses(root:Path=ROOT,now:datetime|None=None)->dict[str,dict[str,Any]]:
    """Independent FFmpeg positive media, bounded and source-byte-verified.

    This is NEVER a same-work catalogue ID, an Android TV native frame, nor a
    durable Repair success. A changed provider JS or aged receipt loses effect.
    Only controls with decoded frames AND audio, source episode coordinates,
    distinct media hosts/paths and a negative missing episode can be used to
    classify current-census transport conflicts as read-only diagnostics.
    """
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None: now=now.replace(tzinfo=timezone.utc)
    try:
        manifest=json.loads((root/"manifest.json").read_text(encoding="utf-8"))
    except (OSError,ValueError):
        return {}
    entries={cid(row.get("id")):row for row in manifest.get("scrapers") or []
             if isinstance(row,dict) and cid(row.get("id"))}
    found={}
    for path in sorted((root/"automation").glob("brain-source-pinned-ffmpeg-decoder-witness-*.json"))[:64]:
        try: report=json.loads(path.read_text(encoding="utf-8"))
        except (OSError,ValueError): continue
        if not isinstance(report,dict) or report.get("schemaVersion")!=1:continue
        pid=cid(report.get("providerId"));lane=cid(report.get("mediaType"))
        if lane not in {"anime","tv","movie"} or not pid:continue
        row=entries.get(pid)
        if not row or row.get("enabled") is not True:continue
        if lane not in {cid(x) for x in row.get("canonicalSupportedTypes") or row.get("supportedTypes") or []}:continue
        if any(report.get(k) is not False for k in (
                "officialNuvioTvDecoded","catalogueContentIdentityVerified",
                "providerRepairAccepted","productionPublicationAuthority")):continue
        if report.get("scope")!="read_only_published_js_real_ffmpeg":continue
        if report.get("distinctMediaHostPaths") is not True:continue
        if not isinstance(report.get("providerJsSha256"),str):continue
        try:
            observed=datetime.fromisoformat(str(report.get("observedAtUtc") or ""))
        except (TypeError,ValueError):continue
        if observed.tzinfo is None:continue
        age=now-observed.astimezone(timezone.utc)
        if not timedelta(0)<=age<=timedelta(days=14):continue
        relative=str(row.get("filename") or "")
        provider_root=(root/"providers").resolve()
        js=(root/relative).resolve()
        if not js.is_relative_to(provider_root) or not js.is_file() or js.suffix!=".js":continue
        if hashlib.sha256(js.read_bytes()).hexdigest()!=report["providerJsSha256"]:continue
        fixtures=report.get("fixtures") or []
        negatives=report.get("negativeFixtures") or []
        if not isinstance(fixtures,list) or len(fixtures)<2 or not isinstance(negatives,list) or not negatives:continue
        if report.get("realDecodedEpisodes")!=len(fixtures) or report.get("negativeControlsPassed")!=len(negatives):continue
        if not all(isinstance(item,dict) and item.get("verdict")=="decoded" and
                   item.get("sourceCoordinateMatched") is True and
                   type(item.get("workerStreamCount")) is int and item["workerStreamCount"]>0 and
                   item.get("workerBudgetDenied")==0 and
                   isinstance(item.get("decode"),dict) and
                   item["decode"].get("verdict")=="real_video_and_audio_decoded" and
                   type(item["decode"].get("decodedFrames")) is int and
                   item["decode"]["decodedFrames"]>0 and
                   bool(item["decode"].get("videoCodec")) and
                   bool(item["decode"].get("audioCodec"))
                   for item in fixtures):continue
        if not all(isinstance(item,dict) and item.get("verdict")=="expected_zero" and
                   item.get("workerStreamCount")==0 for item in negatives):continue
        found[pid]={"provider":pid,"lane":lane,"decodedEpisodes":len(fixtures),
                    "negativeEpisodes":len(negatives),"latestJsBytesMatched":True,
                    "readOnlySource":path.relative_to(root).as_posix(),
                    "officialNativeDecoderVerified":False,"catalogueIdentityVerified":False,
                    "automaticPublicationAllowed":False}
    return found


def load(path:Path)->dict[str,Any]:
    value=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value,dict): raise ValueError(f"{path} must contain an object")
    return value

def scalar(value:Any, default:str="unknown")->str:
    text=str(value or "").strip()
    return text or default

def cid(value:Any)->str:
    return str(value or "").strip().casefold().replace("_","-")

def active_manifest_providers(*payloads:dict[str,Any])->set[str]:
    active:set[str]=set()
    for payload in payloads:
        if not isinstance(payload,dict):
            continue
        for row in payload.get("scrapers") or []:
            if not isinstance(row,dict) or row.get("enabled") is False:
                continue
            provider=cid(row.get("id"))
            if provider:
                active.add(provider)
    return active

def observed_provider_ids(payload:dict[str,Any] | None)->set[str]:
    if not isinstance(payload,dict):
        return set()
    return {
        cid(row.get("provider_id"))
        for row in payload.get("rows") or []
        if isinstance(row,dict) and cid(row.get("provider_id"))
    }

def dynamic_variant_debt(payload:dict[str,Any] | None)->dict[str,dict[str,Any]]:
    """Return current execution-proven completeness debt without granting proof authority."""
    debt:dict[str,dict[str,Any]]={}
    if not isinstance(payload,dict):
        return debt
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
        if announced < 2 or not (state in DYNAMIC_VARIANT_GAP_STATES or returned < announced):
            continue
        current=debt.setdefault(provider,{
            "provider":provider,
            "announcedVariantCandidates":0,
            "streamsReturned":0,
            "states":set(),
            "qualityHeights":set(),
            "semanticTypes":set(),
        })
        current["announcedVariantCandidates"]=max(int(current["announcedVariantCandidates"]),announced)
        current["streamsReturned"]=max(int(current["streamsReturned"]),returned)
        current["states"].add(state or "unknown")
        current["qualityHeights"].update(
            int(value) for value in row.get("announced_quality_heights") or []
            if str(value or "").isdigit() and int(value)>0
        )
        semantic=str(row.get("semantic_type") or "").strip().casefold()
        if semantic:
            current["semanticTypes"].add(semantic)
    for current in debt.values():
        current["states"]=sorted(current["states"])
        current["qualityHeights"]=sorted(current["qualityHeights"])
        current["semanticTypes"]=sorted(current["semanticTypes"])
    return debt

def action_for(status:str, depth:str, issue:str)->tuple[str,str]:
    s=status.upper(); d=depth.lower(); i=issue.lower()
    # Final causal status is stronger than an older dominantIssue. A provider
    # that currently proves lookup/player depth must not regress to transport
    # merely because one lane also recorded an HTTP/network error earlier.
    if "HARNESS" in s or "CLIENT TRANSPORT GAP" in s or "WAF/ANTIBOT" in s:
        return "harness-compatibility", "compare browser/native/residential transport and route client-owned gaps away from provider mutation"
    if "CANDIDATE OK" in s:
        return "candidate-replay", "replay/rematerialize retained candidate knowledge against current bytes before new mutation"
    if "PARTIAL OK" in s:
        return "missing-lanes", "protect green lanes and batch-test only missing semantic lanes"
    if "CHAIN REACHED" in s or "chain_reached" in d:
        return "terminal-extraction", "apply/test shared terminal-player extraction profile to the whole capability family"
    if "ROUTE PROVEN" in s or "lookup_only" in d:
        return "route-to-terminal", "replay proven routes in batch and apply shared detail/player traversal profile"
    if "NETWORK BLOCKED" in s:
        return "transport", "refresh domain/upstream transport and residential/native evidence before provider-local code changes"
    # Issue-only WAF/network evidence is a fallback only when the final census
    # has no deeper semantic proof.
    if "waf_challenge" in i:
        return "harness-compatibility", "qualify browser/native/residential transport before any provider mutation"
    if "network_http_error" in i or "network_exception" in i:
        return "transport", "refresh transport authority before provider-local code changes"
    return "learning", "queue by signature for Brain learning; provider-local repair only after shared profiles fail"

def action_for_row(row:dict[str,Any], depth:str, issue:str)->tuple[str,str]:
    blocker_class=normalize_blocker_class(row.get("blockerClass"))
    if blocker_class in ACTIONABLE_BLOCKER_CLASSES:
        meta=BLOCKER_CLASSES[blocker_class]
        return meta["handler"], f"{meta['label']}: {meta['action']}"
    status=scalar(row.get("status"))
    replay=" ".join(str(value or "") for value in row.get("residentialProviderReplayEvidence") or []).casefold()
    if status.upper()=="NO PROOF" and row.get("repairEligible") is True:
        if "provider_zero_before_provider_network" in replay:
            return (
                "learning",
                "residential full-provider replay disproved transport ownership; learn a provider-side request/route strategy before mutation",
            )
        return (
            "learning",
            "final census NO PROOF remains repair/Learning-owned; issue-only WAF/network text cannot recreate harness or transport ownership",
        )
    return action_for(status,depth,issue)

def fresh_source_media_lanes(row:dict[str,Any])->tuple[list[str],list[str],list[str]]:
    """Only explicit media observations from THIS source run protect a lane.

    A retained old positive must not suppress a new failed source probe. The
    status projection is diagnostic-only; it cannot invent positive lanes.
    """
    declared={cid(x) for x in row.get("declaredLanes") or [] if cid(x) in {"movie","tv","anime"}}
    if not declared or row.get("testedThisRun") is not True:
        return [],[],sorted(declared)
    if str(row.get("status") or "").upper()=="DISABLED":
        return [],[],sorted(declared)
    observed=set()
    pending=set()
    for entry in row.get("latestLaneVerdicts") or []:
        if not isinstance(entry,str) or "=" not in entry:
            continue
        lane, _, raw=entry.partition("=")
        lane=cid(lane)
        verdict=raw.strip().split("/",1)[0].strip().casefold()
        if lane in declared and verdict in {"ok","playable_verified","playable_unverified"}:
            observed.add(lane)
            if verdict=="playable_unverified":
                pending.add(lane)
    if isinstance(row.get("mediaPositiveLanes"),list):
        observed &= {cid(x) for x in row["mediaPositiveLanes"]}
    if isinstance(row.get("identityPendingLanes"),list):
        pending &= {cid(x) for x in row["identityPendingLanes"]}
    verified={cid(x) for x in row.get("currentVerifiedLanes") or []}
    pending=(pending & observed)-verified
    return sorted(observed),sorted(pending),sorted(declared-observed)


def identity_proof_families(rows:list[dict[str,Any]], patches:dict, caps:dict,
                            disabled_ids:set[str], allowed_fresh:set[str]|None)->list[dict[str,Any]]:
    """A read-only, family-scoped queue for positive media without identity.

    It is intentionally separate from Repair groups and is NEVER a provider
    mutation, publication, native decode or proof of the right film/episode.
    """
    buckets:dict[tuple[str,str,str,str],list[dict[str,Any]]]=defaultdict(list)
    for row in rows:
        if not isinstance(row,dict):
            continue
        provider=cid(row.get("provider"))
        if not provider or provider in disabled_ids:
            continue
        if allowed_fresh is not None and provider not in allowed_fresh:
            continue
        observed,pending,missing=fresh_source_media_lanes(row)
        if not observed or not pending:
            continue
        patch=patches.get(provider) if isinstance(patches.get(provider),dict) else {}
        cap=caps.get(provider) if isinstance(caps.get(provider),dict) else {}
        family=scalar(patch.get("source_runtime_family") or patch.get("runtime_family") or patch.get("capability") or cap.get("strategy"))
        strategy=scalar(cap.get("strategy") or patch.get("capability"))
        for lane in pending:
            mode="movie-title-duration-with-independent-source-title" if lane=="movie" else "episode-source-title-and-season-episode"
            buckets[(lane,mode,strategy,family)].append({
                "provider":provider, "lane":lane,
                "protectedMediaLanes":observed,
                "missingMediaLanes":missing,
                "requiredEvidence":(
                    "independent original title/year plus complete native measured duration with 10/20-percent tiers; contradictory title or incomplete HLS cannot pass"
                    if lane=="movie" else
                    "independent provider-owned source title and exact season/episode, plus official NuvioTV moving-scene/decoder evidence; duration alone cannot pass"
                ),
            })
    return [{
        "familyId":"|".join(key),
        "lane":key[0],
        "proofMode":key[1],
        "capabilityStrategy":key[2],
        "runtimeFamily":key[3],
        "providerCount":len(members),
        "providers":sorted(member["provider"] for member in members),
        "tasks":sorted(members,key=lambda member:member["provider"]),
        "executionPolicy":"diagnostic-only-no-provider-mutation",
        "sourceIdentityRequired":True,
        "officialNativeDecoderRequired":True,
        "automaticPublicationAllowed":False,
    } for key,members in sorted(buckets.items())]


def causal_scope_for_row(
    provider:str,
    row:dict[str,Any],
    depth:str,
    issue:str,
    *,
    dynamic_debt:dict[str,Any] | None,
    brain_required:bool,
    authority_rediscovery:set[str],
    environment_owned:set[str],
)->tuple[str,str]:
    # A measured blocker owns its Brain handler before harness/authority gates.
    # Classification routes work to an actionable skill; it never bypasses the
    # identity, playback or publication gates.
    blocker_class=normalize_blocker_class(row.get("blockerClass"))
    if blocker_class in ACTIONABLE_BLOCKER_CLASSES:
        meta=BLOCKER_CLASSES[blocker_class]
        return meta["handler"], f"{meta['label']}: {meta['action']}"
    if provider in environment_owned:
        return (
            "harness-compatibility",
            "current census assigns transport/harness ownership; compare browser/native/residential transport before any provider mutation",
        )
    fresh_positive, _fresh_identity_pending, fresh_missing=fresh_source_media_lanes(row)
    if brain_required and fresh_positive and fresh_missing and row.get("status")!="CANDIDATE OK":
        return (
            "mixed-lane-learning",
            "source-current terminal media exists on protected lanes; diagnose ONLY missing lanes through Brain read-only family learning, retain independent identity proof debt and prohibit broad provider mutation",
        )
    if provider in authority_rediscovery:
        observed_scope, _observed_reason = action_for_row(row, depth, issue)
        if observed_scope in {"transport", "harness-compatibility"}:
            return (
                observed_scope,
                "domain/backend authority is unresolved, but current transport evidence must be reproduced through browser/native/residential clients before any Domain or provider mutation",
            )
        return (
            "learning",
            "domain/backend authority is unresolved but is not a prerequisite for read-only Brain diagnosis; learn from current runtime evidence while keeping production mutation gated",
        )
    if dynamic_debt and not brain_required:
        return (
            "variant-coverage",
            "current execution proves playable output but fewer variants than the provider announced; keep publication authority unchanged and send completeness repair to Brain Learning",
        )
    return action_for_row(row,depth,issue)


def depth_class(values:list[str])->str:
    lowered={str(v).split("=",1)[-1].strip().lower() for v in values if str(v).strip()}
    if "chain_reached" in lowered: return "chain"
    if "lookup_only" in lowered: return "lookup"
    if lowered-{ "none" }: return "other"
    return "none"

def issue_class(value:str)->str:
    text=value.lower().split("×",1)[0].strip()
    if "waf_challenge" in text: return "waf_challenge"
    if "network_http_error" in text: return "network_http_error"
    if "network_exception" in text: return "network_exception"
    if "network_zero_result" in text: return "network_zero_result"
    return text or "unknown"

def causal_issue_for_row(row:dict[str,Any])->str:
    """Prefer the causal stage from a full-provider replay that reclassified ownership.

    The census keeps its original lane verdicts as historical observation. Once
    a residential full-provider replay leaves a repairable NO PROOF row with
    sanitized replay evidence, those old WAF/network labels must not define the
    next Brain family. The replay evidence is durable while a derived
    reclassification flag may be dropped by a later census render. Use its stage
    only when all retained replay lanes agree on one provider-owned stage.
    """
    fallback=issue_class(scalar(row.get("dominantIssue")))
    if str(row.get("status") or "").strip().upper()!="NO PROOF" or row.get("repairEligible") is not True:
        return fallback
    stages:set[str]=set()
    for value in row.get("residentialProviderReplayEvidence") or []:
        text=str(value or "").strip().casefold()
        for part in text.split(","):
            part=part.strip()
            if not part.startswith("stage="):
                continue
            stage=part.split("=",1)[1].strip()
            if stage.startswith("provider_") and len(stage)<=96:
                stages.add(stage)
    return next(iter(stages)) if len(stages)==1 else fallback

def main()->int:
    ap=argparse.ArgumentParser()
    ap.add_argument("--status",type=Path,default=STATUS)
    ap.add_argument("--sharded-census",type=Path,default=SHARDED)
    ap.add_argument(
        "--fallback-sharded-census",
        type=Path,
        default=None,
        help="Optional last all-provider fan-out ledger. Current observed providers always override fallback debt.",
    )
    ap.add_argument("--overrides",type=Path,default=OVERRIDES)
    ap.add_argument("--manifest",type=Path,default=MANIFEST)
    ap.add_argument("--vf-manifest",type=Path,default=VF_MANIFEST)
    ap.add_argument("--output",type=Path,default=OUTPUT)
    args=ap.parse_args()
    status=load(args.status); overrides=load(args.overrides)
    manifest=load(args.manifest) if args.manifest.is_file() else {}
    vf_manifest=load(args.vf_manifest) if args.vf_manifest.is_file() else {}
    sharded=load(args.sharded_census) if args.sharded_census.is_file() else {}
    fallback=(
        load(args.fallback_sharded_census)
        if args.fallback_sharded_census is not None and args.fallback_sharded_census.is_file()
        else {}
    )
    current_observed=observed_provider_ids(sharded)
    fallback_debt=dynamic_variant_debt(fallback)
    current_debt=dynamic_variant_debt(sharded)
    # Partial/unresolved census runs must not erase completeness debt for green
    # providers they did not observe. Conversely a provider actually retested
    # in the current run supersedes the global fallback even when the fresh
    # result proves no remaining fan-out gap.
    completeness_debt={
        provider:value
        for provider,value in fallback_debt.items()
        if provider not in current_observed
    }
    completeness_debt.update(current_debt)
    # Current lifecycle authority outranks both current and retained fan-out evidence.
    # Keep observations in their immutable evidence ledgers; never dispatch an off provider.
    disabled_ids={cid(value) for value in status.get("lifecycleDisabledQueue") or [] if cid(value)}
    disabled_ids.update(cid(row.get("provider")) for row in status.get("providers") or []
                        if isinstance(row,dict) and str(row.get("status") or "").strip().casefold()=="disabled")
    # Archived/off-manifest providers must never re-enter Brain work from a stale
    # historical census row. Empty synthetic manifests keep legacy unit tests intact.
    active_ids=active_manifest_providers(manifest,vf_manifest)
    if active_ids:
        inactive_ids={
            cid(row.get("provider")) for row in status.get("providers") or []
            if isinstance(row,dict) and cid(row.get("provider")) and cid(row.get("provider")) not in active_ids
        }
        disabled_ids.update(inactive_ids)
    disabled_dynamic=sorted(set(completeness_debt)&disabled_ids)
    completeness_debt={provider:debt for provider,debt in completeness_debt.items() if provider not in disabled_ids}
    authority_rediscovery={cid(value) for value in status.get("authorityRediscoveryQueue") or [] if cid(value)}-disabled_ids
    environment_owned={cid(value) for value in [
        *(status.get("environmentQueue") or []),
        *(status.get("targetedTransportBlockedQueue") or []),
    ] if cid(value)}-disabled_ids
    overlap=authority_rediscovery & environment_owned
    if overlap:
        raise RuntimeError(f"causal queue overlap authority/environment: {sorted(overlap)}")
    patches=overrides.get("provider_patches") if isinstance(overrides.get("provider_patches"),dict) else {}
    caps=overrides.get("provider_capabilities") if isinstance(overrides.get("provider_capabilities"),dict) else {}
    groups:dict[tuple[str,...],list[dict[str,Any]]]=defaultdict(list)
    rows=status.get("providers") if isinstance(status.get("providers"),list) else []
    media_summary=status.get("mediaEvidence") if isinstance(status.get("mediaEvidence"),dict) else {}
    allowed_fresh=(
        {cid(x) for x in media_summary.get("mediaPositiveFreshProviders") or []}
        if media_summary.get("productionManifestFiltered") is True
        else None
    )
    proof_families=identity_proof_families(rows,patches,caps,disabled_ids,allowed_fresh)
    status_ids={cid(row.get("provider")) for row in rows if isinstance(row,dict)}
    decoder_witnesses={pid:record for pid,record in read_current_byte_decoder_witnesses().items()
                       if pid not in disabled_ids and pid in status_ids}
    for row in rows:
        if not isinstance(row,dict):
            continue
        pid=cid(row.get("provider"))
        if not pid or pid in disabled_ids:
            continue
        dynamic_debt=completeness_debt.get(pid)
        brain_required=row.get("brainCheckRequired") is True
        if not brain_required and not dynamic_debt:
            continue
        patch=patches.get(pid) if isinstance(patches.get(pid),dict) else {}
        cap=caps.get(pid) if isinstance(caps.get(pid),dict) else {}
        family=scalar(patch.get("source_runtime_family") or patch.get("runtime_family") or patch.get("capability") or cap.get("strategy"))
        strategy=scalar(cap.get("strategy") or patch.get("capability"))
        depth=depth_class(list(row.get("evidenceDepth") or []))
        issue=causal_issue_for_row(row)
        blocker_class=normalize_blocker_class(row.get("blockerClass"))
        scope,action=causal_scope_for_row(
            pid,row,depth,issue,
            dynamic_debt=dynamic_debt,
            brain_required=brain_required,
            authority_rediscovery=authority_rediscovery,
            environment_owned=environment_owned,
        )
        # Current JS successfully decoded real video+audio on independent GitHub
        # egress but the census returned no streams on the SAME JS bytes. That
        # is a cross-environment discrepancy, NOT evidence for another player
        # mutation. Do not mix it into a route/terminal-extraction family.
        decoded=decoder_witnesses.get(pid)
        decoded_conflict=bool(decoded and decoded["lane"] in {cid(x) for x in row.get("declaredLanes") or []}
                              and decoded["lane"] not in fresh_source_media_lanes(row)[0]
                              and brain_required)
        if decoded_conflict:
            scope="harness-compatibility"
            action=("independent source-byte-pinned real FFmpeg video+audio decoded this lane "
                    "but current census yielded no media: diagnose client/egress/headers, then "
                    "official NuvioTV work identity; do not mutate a known-decodable provider "
                    "to satisfy an environmental false negative")
        # Normal provider failures batch broadly by repair scope + capability.
        # Harness failures are different: transport causality is already known
        # here, so browser-only/TLS divergence must never share an experiment
        # family with "challenged even through residential exit". Mixing those
        # signatures teaches contradictory client strategies.
        harness_class=("source-pinned-ffmpeg-vs-census" if decoded_conflict
                       else scalar(row.get("harnessTransportClass"), "not-applicable"))
        runtime_family_key = family if family not in {"unknown", "none", "not-applicable"} else "unknown"
        # Provider-owned repair families must preserve runtime topology. The same
        # capability strategy over HTML, JSON/API or other provider families is
        # not evidence that one oracle applies to every topology. Harness-owned
        # failures remain grouped by transport signature instead.
        if blocker_class in ACTIONABLE_BLOCKER_CLASSES:
            scope=BLOCKER_CLASSES[blocker_class]["handler"]
            action=f"{BLOCKER_CLASSES[blocker_class]['label']}: {BLOCKER_CLASSES[blocker_class]['action']}"
            key=(scope,strategy,"blocker:"+blocker_class)
        elif scope=="harness-compatibility":
            key=(scope,strategy,"harness:"+harness_class)
        else:
            key=(
                scope,
                strategy,
                "runtime:"+runtime_family_key,
                "issue:"+issue,
                "depth:"+depth,
            )
        groups[key].append({
            "provider":pid,
            "status":scalar(row.get("status")),
            "runtimeFamily":family,
            "evidenceDepth":depth,
            "issueClass":issue,
            "harnessTransportClass":harness_class,
            "blockerClass":blocker_class if blocker_class in ACTIONABLE_BLOCKER_CLASSES else "",
            "sourcePinnedDecoderWitness":decoded if decoded_conflict else None,
            "declaredLanes":row.get("declaredLanes") or [],
            "currentVerifiedLanes":row.get("currentVerifiedLanes") or [],
            "freshMediaProtectedLanes":fresh_source_media_lanes(row)[0],
            "freshMissingMediaLanes":fresh_source_media_lanes(row)[2],
            "freshIdentityPendingLanes":fresh_source_media_lanes(row)[1],
            "action":action,
            "selectionAuthority":(
                "provider-census-sharded-latest.json:dynamic-variant-debt"
                if dynamic_debt and not brain_required
                else "provider-census-status.json:brainCheckRequired"
            ),
            "dynamicVariantCoverage":dynamic_debt if dynamic_debt else None,
        })
    # An active manifest provider the current census has not observed yet is
    # still unresolved work: it is an offline-activated candidate whose live
    # native validation is pending. Keep it in the replay lane on every
    # rebuild so a census-only refresh can never drop it from coverage.
    for pid in sorted(active_ids-status_ids-disabled_ids):
        patch=patches.get(pid) if isinstance(patches.get(pid),dict) else {}
        cap=caps.get(pid) if isinstance(caps.get(pid),dict) else {}
        family=scalar(patch.get("source_runtime_family") or patch.get("runtime_family") or patch.get("capability") or cap.get("strategy"))
        strategy=scalar(cap.get("strategy") or patch.get("capability"))
        key=(
            "candidate-replay",
            strategy,
            "runtime:"+family,
            "issue:live_native_validation_pending",
            "depth:none",
        )
        groups[key].append({
            "provider":pid,
            "status":"NO PROOF",
            "runtimeFamily":family,
            "evidenceDepth":"none",
            "issueClass":"live_native_validation_pending",
            "harnessTransportClass":"not-applicable",
            "blockerClass":"",
            "sourcePinnedDecoderWitness":None,
            "declaredLanes":[],
            "currentVerifiedLanes":[],
            "freshMediaProtectedLanes":[],
            "freshMissingMediaLanes":[],
            "freshIdentityPendingLanes":[],
            "action":"prove current offline-activated provider bytes under live native validation before any provider mutation",
            "selectionAuthority":"active manifest provider missing from census: live native validation pending",
            "dynamicVariantCoverage":None,
        })
    out_groups=[]
    for key,members in groups.items():
        scope,strategy=key[:2]
        signature_key = key[2] if len(key)>2 else ""
        issue_signature_key = key[3] if len(key)>3 else ""
        depth_signature_key = key[4] if len(key)>4 else ""
        transport_signature=(
            signature_key.split(":",1)[1]
            if signature_key.startswith("harness:")
            else "not-applicable"
        )
        blocker_class=(
            signature_key.split(":",1)[1]
            if signature_key.startswith("blocker:")
            else ""
        )
        runtime_family_signature=(
            signature_key.split(":",1)[1]
            if signature_key.startswith("runtime:")
            else "not-applicable"
        )
        causal_issue_signature=(
            issue_signature_key.split(":",1)[1]
            if issue_signature_key.startswith("issue:")
            else "not-applicable"
        )
        evidence_depth_signature=(
            depth_signature_key.split(":",1)[1]
            if depth_signature_key.startswith("depth:")
            else "not-applicable"
        )
        providers=sorted(m["provider"] for m in members)
        families=sorted({scalar(m.get("runtimeFamily")) for m in members})
        depths=sorted({scalar(m.get("evidenceDepth")) for m in members})
        issues=sorted({scalar(m.get("issueClass")) for m in members})
        harness_classes=sorted({
            scalar(m.get("harnessTransportClass"))
            for m in members
            if scalar(m.get("harnessTransportClass")) != "not-applicable"
        })
        action=scalar(members[0].get("action"),"queue by signature for Brain learning")
        dynamic_members=sorted(m["provider"] for m in members if isinstance(m.get("dynamicVariantCoverage"),dict))
        authorities=sorted({scalar(m.get("selectionAuthority")) for m in members})
        out_groups.append({
            "groupId":"|".join(key),
            "repairScope":scope,
            "runtimeFamilies":families,
            "runtimeFamilySignature":runtime_family_signature,
            "causalIssueSignature":causal_issue_signature,
            "evidenceDepthSignature":evidence_depth_signature,
            "capabilityStrategy":strategy,
            "evidenceDepths":depths,
            "dominantIssues":issues,
            "harnessTransportClasses":harness_classes,
            "transportSignature":transport_signature,
            "blockerClass":blocker_class,
            "blockerHandler":(
                BLOCKER_CLASSES[blocker_class]["handler"]
                if blocker_class in BLOCKER_CLASSES else ""
            ),
            "providerCount":len(providers),
            "providers":providers,
            "freshMediaProtection":{
                member["provider"]:{"protectedLanes":member["freshMediaProtectedLanes"],
                                    "missingLanes":member["freshMissingMediaLanes"],
                                    "identityPendingLanes":member["freshIdentityPendingLanes"]}
                for member in members if member["freshMediaProtectedLanes"]
            },
            "action":action,
            "selectionAuthorities":authorities,
            "dynamicVariantProviders":dynamic_members,
            "sourcePinnedDecoderWitnesses":{
                member["provider"]:member["sourcePinnedDecoderWitness"]
                for member in members if member.get("sourcePinnedDecoderWitness")
            },
            "executionPolicy":("diagnostic-only-no-provider-mutation" if any(
                member.get("sourcePinnedDecoderWitness") for member in members
            ) else "batch-first"),
            "providerLocalFallback":"only-after-shared-profile-failure",
        })
    out_groups.sort(key=lambda x:(-x["providerCount"],x["repairScope"],x["capabilityStrategy"],x.get("transportSignature",""),x["groupId"]))
    payload={
        "schemaVersion":1,
        "sourceRunId":status.get("runId"),
        "sourceTriggerSha":status.get("triggerSha"),
        "unresolvedProviderCount":sum(x["providerCount"] for x in out_groups),
        "identityProofProviderCount":len({pid for family in proof_families for pid in family["providers"]}),
        "identityProofLaneCount":sum(len(family["tasks"]) for family in proof_families),
        "identityProofFamilyCount":len(proof_families),
        "sourcePinnedDecodedMediaProviderCount":len(decoder_witnesses),
        "sourcePinnedDecodedMediaWitnesses":sorted(decoder_witnesses.values(),key=lambda x:x["provider"]),
        "identityProofFamilies":proof_families,
        "dynamicVariantProviderCount":len(completeness_debt),
        "dynamicVariantProviders":sorted(completeness_debt),
        "lifecycleSuppressedDynamicProviders":disabled_dynamic,
        "dynamicVariantCurrentObservedProviders":sorted(provider for provider in current_observed if not active_ids or provider in active_ids),
        "dynamicVariantFallbackUsed":bool(fallback_debt),
        "groupCount":len(out_groups),
        "executionModel":{
            "default":"family/signature batch",
            "liveProbeConcurrency":"audit_provider_quick_yield ThreadPool",
            "fixturePolicy":"adaptive rotating corpus per lane",
            "providerLocalRepair":"exception path only",
            "identityProof":"read-only independent source/native proof; never provider mutation or publication",
            "mixedMediaLanes":"Brain Learning must protect current media-positive lanes and isolate missing lanes",
        },
        "groups":out_groups,
    }
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"PROVIDER_REPAIR_BATCH_PLAN_OK providers={payload['unresolvedProviderCount']} groups={payload['groupCount']} identity_proof_providers={payload['identityProofProviderCount']} identity_proof_lanes={payload['identityProofLaneCount']} identity_families={payload['identityProofFamilyCount']}")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
