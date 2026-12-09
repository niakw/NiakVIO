#!/usr/bin/env python3
"""Source-positive exact fixture -> official NuvioTV replay (diagnostic only).

A rotating fixture cannot replace the film/episode that actually produced media.
No native success, publication, repair or identity authority is manufactured.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
from rotating_corpus import all_fixtures, canonical_lane, fixture_by_slug
from build_provider_repair_batch_plan import cid, identity_proof_families

def load(path: Path) -> dict[str, Any]:
    value=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value,dict):
        raise ValueError(f"{path}: expected object")
    return value

def identity(f:dict[str,Any])->tuple:
    return (
        str(f.get("tmdbId") or "").strip(),canonical_lane(f),
        int(f.get("season") or 0),int(f.get("episode") or 0),
        int(f.get("year") or 0)," ".join(str(f.get("title") or "").casefold().split()),
    )

def fixture_slug(f:dict[str,Any],corpus:list[dict[str,Any]])->str:
    slug=str(f.get("slug") or "").strip()
    if slug:
        resolved=fixture_by_slug(slug)
        if identity(resolved)!=identity(f):
            raise ValueError("source fixture slug contradicts canonical title/TMDB/episode")
        return slug
    # Some real legacy regression envelopes lack a slug (Nakios movie).
    # Resolve using the entire independent canonical work identity, never
    # title/TMDB supplied by a provider's presentation label.
    matches=sorted({r["slug"] for r in corpus if identity(r)==identity(f)})
    if len(matches)!=1:
        raise ValueError("source-positive work lacks a unique canonical fixture")
    return matches[0]

def compile_targets(
    status:dict[str,Any],source:dict[str,Any],request:dict[str,Any],
    overrides:dict[str,Any],raw_path:Path,
    corpus:list[dict[str,Any]]|None=None,
)->dict[str,Any]:
    run=str(status.get("runId") or "")
    sha=str(status.get("triggerSha") or "").casefold()
    if not re.fullmatch(r"[0-9]{6,18}",run) or not re.fullmatch(r"[a-f0-9]{40}",sha):
        raise ValueError("invalid pinned Census source")
    if run!=str(request.get("sourceCensusRunId") or ""):
        raise ValueError("stale source-positive request")
    if raw_path.name!=f"current-bytes-full-provider-census-{run}.json":
        raise ValueError("source-positive report belongs to a different Census")
    if not isinstance(source.get("rows"),list) or not source["rows"]:
        raise ValueError("missing source-census observations")
    if type(source.get("provider_count")) is not int or len(source.get("selected_providers") or [])!=source["provider_count"]:
        raise ValueError("incoherent source-census provider selection")
    active={cid(p) for p in (status.get("mediaEvidence") or {}).get("mediaPositiveFreshProviders") or []}
    if (status.get("mediaEvidence") or {}).get("productionManifestFiltered") is not True:
        raise ValueError("not production-manifest-filtered")
    state={cid(row.get("provider")):row for row in status.get("providers") or []
           if isinstance(row,dict) and cid(row.get("provider"))}
    off={cid(x) for x in status.get("lifecycleDisabledQueue") or []}
    off|={p for p,v in state.items() if v.get("status")=="DISABLED"}
    if active & off:
        raise ValueError("disabled provider has purported active proof")
    observed={cid(p) for p in source.get("selected_providers") or []}
    families=identity_proof_families(
        list(state.values()),overrides.get("provider_patches") or {},
        overrides.get("provider_capabilities") or {},off,active)
    eligible={(t["provider"],t["lane"]):f["familyId"]
              for f in families for t in f["tasks"]}
    target_rows=request.get("targetTasks")
    cap=request.get("maxNativeTasks")
    if type(cap) is not int or cap<1 or cap>8 or not isinstance(target_rows,list) or not 1<=len(target_rows)<=cap:
        raise ValueError("invalid bounded native work cohort")
    if corpus is None:
        corpus=all_fixtures()
    index:dict[tuple[str,str],list[dict[str,Any]]]={}
    for row in source["rows"]:
        if isinstance(row,dict):
            index.setdefault((cid(row.get("provider_id")),cid(row.get("semantic_type"))),[]).append(row)
    tasks=[]
    seen=set()
    for item in target_rows:
        if not isinstance(item,dict):
            raise ValueError("invalid target row")
        p,l=cid(item.get("provider")),cid(item.get("lane"))
        k=(p,l)
        if k in seen or l not in {"movie","tv","anime"} or k not in eligible or p not in active or p not in observed:
            raise ValueError(f"{p}/{l}: missing fresh active identity-proof authority")
        seen.add(k)
        status_row=state[p]
        if status_row.get("testedThisRun") is not True or l not in (status_row.get("identityPendingLanes") or []):
            raise ValueError(f"{p}/{l}: source identity-pending lane not fresh")
        positives=[
            r for r in index.get(k,[])
            if r.get("status")=="playable_unverified"
            and type(r.get("playable")) is int and r["playable"]>0
            and r.get("contradictions")==0 and r.get("verified")==0
            and r.get("identity_safe") is True
        ]
        if len(positives)!=1:
            raise ValueError(f"{p}/{l}: not uniquely source-positive")
        raw=positives[0]
        samples=[
            x["fixture"] for x in (raw.get("samples") or [])
            if isinstance(x,dict) and isinstance(x.get("fixture"),dict)
            and x.get("status")=="playable_unverified"
            and type(x.get("playable")) is int and x["playable"]>0
            and x.get("contradictions")==0
        ]
        if len(samples)!=1 or identity(samples[0])!=identity(raw.get("fixture") or {}):
            raise ValueError(f"{p}/{l}: source fixture not independently observed positive")
        f=samples[0]
        if canonical_lane(f)!=l:
            raise ValueError("source-positive category disagrees with fixture")
        slug=fixture_slug(f,corpus)
        tasks.append({
            "provider":p,"lane":l,"fixture":slug,
            "sourceCensusRunId":run,"sourceCensusSha":sha,
            "sourceFixtureTmdbId":str(f.get("tmdbId")),
            "sourceFixtureSeason":int(f.get("season") or 0),
            "sourceFixtureEpisode":int(f.get("episode") or 0),
            "identityProofFamily":eligible[k],
            "requiresCorrectWork":True,"requiresOfficialNativeDecode":True,
            "proofAuthority":False,"publicationAuthority":False,
            "providerMutationAuthority":False,
        })
    return {
        "schemaVersion":1,"authority":"source-positive-native-replay-request-only",
        "sourceCensusRunId":run,"sourceCensusSha":sha,
        "taskCount":len(tasks),"providerCount":len({t["provider"] for t in tasks}),
        "identityProofFamilyCount":len({t["identityProofFamily"] for t in tasks}),
        "nativeDecodedCount":None,"proofAuthority":False,
        "publicationAuthority":False,"providerMutationAuthority":False,
        "tasks":tasks,
    }

def main()->int:
    ap=argparse.ArgumentParser()
    ap.add_argument("--status",type=Path,default=ROOT/"automation/provider-census-status.json")
    ap.add_argument("--trigger",type=Path,default=ROOT/".github/triggers/native-source-identity-replay.json")
    ap.add_argument("--overrides",type=Path,default=ROOT/"provider-overrides.json")
    ap.add_argument("--source-census",type=Path)
    ap.add_argument("--output",type=Path,required=True)
    a=ap.parse_args()
    state,trigger=load(a.status),load(a.trigger)
    raw=a.source_census or ROOT/"automation"/f"current-bytes-full-provider-census-{trigger.get('sourceCensusRunId')}.json"
    out=compile_targets(state,load(raw),trigger,load(a.overrides),raw)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("FIELD_SOURCE_PINNED_NATIVE_IDENTITY_REPLAY"
          f" run={out['sourceCensusRunId']} providers={out['providerCount']}"
          f" tasks={out['taskCount']} families={out['identityProofFamilyCount']}"
          " source_positive_only=true native_decoded=false identity_proven=false"
          " provider_mutation=false publication=false")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
