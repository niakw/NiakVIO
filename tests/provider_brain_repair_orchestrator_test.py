#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts/run_provider_brain_repair.py"
spec=importlib.util.spec_from_file_location("provider_brain_repair",SCRIPT)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# Deterministic horizontal partitioning must cover each provider exactly once.
providers=[f"provider-{i}" for i in range(257)]
for count in (1,2,4,8,16):
    buckets=[set() for _ in range(count)]
    for provider in providers:
        idx=mod.shard_for(provider,count)
        assert 0<=idx<count
        buckets[idx].add(provider)
        assert idx==mod.shard_for(provider,count)
    union=set().union(*buckets)
    assert union==set(providers)
    assert sum(len(x) for x in buckets)==len(providers)

assert mod.chunks(["a","b","c","d","e"],2)==[["a","b"],["c","d"],["e"]]

# Real catalogue path contract: root manifests use providers/... while nested
# catalogue views use ../providers/.... Both must converge to the same bytes.
_manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
_multi = next(
    (str(row.get("id") or "").strip().casefold()
     for row in _manifest.get("scrapers") or []
     if isinstance(row, dict)
     and str(row.get("filename") or "").startswith("providers/")
     and (ROOT / "no-anime" / "manifest.json").is_file()),
    "",
)
if _multi:
    _digests = mod.current_provider_artifact_sha256({_multi})
    assert _multi in _digests and len(_digests[_multi]) == 64, (_multi, _digests)


# A non-publishable Deep exploration parent may cross wave boundaries only
# inside the same Brain sandbox. Exact bytes + SHA are preserved, publication
# authority stays false, and the fresh wave will retest it as baseline.
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    stage1=root/"wave-1"/"stage"
    stage2=root/"wave-2"/"stage"
    rel=Path("providers/runtime-repairs/demo.js")
    payload=b"// safe exploration parent\n"
    digest=mod.hashlib.sha256(payload).hexdigest()
    (stage1/rel).parent.mkdir(parents=True,exist_ok=True)
    (stage1/rel).write_bytes(payload)
    reg1=stage1/"candidates.json"
    reg1.write_text(json.dumps({
        "candidates":[{
            "key":"published:demo",
            "canonical_id":"demo",
            "local_path":str(rel),
            "sha256":digest,
            "brain_exploration_parent":{
                "round":2,
                "reason":"sandbox_diagnostic_progress:returned",
                "productionAccepted":False,
            },
        }]
    }),encoding="utf-8")
    carry=mod.capture_cross_wave_exploration_parents(
        stage1,reg1,{"demo"},source_wave=1
    )
    assert set(carry)=={"demo"},carry
    assert carry["demo"]["candidate"]["brain_cross_wave_exploration_parent"]=={
        "sourceWave":1,
        "sandboxOnly":True,
        "publicationAuthority":False,
        "requiresBaselineRetest":True,
    },carry

    fresh=b"// published baseline\n"
    fresh_rel=Path("providers/demo.js")
    (stage2/fresh_rel).parent.mkdir(parents=True,exist_ok=True)
    (stage2/fresh_rel).write_bytes(fresh)
    reg2=stage2/"candidates.json"
    reg2.write_text(json.dumps({
        "candidates":[{
            "key":"published:demo",
            "canonical_id":"demo",
            "local_path":str(fresh_rel),
            "sha256":mod.hashlib.sha256(fresh).hexdigest(),
        }]
    }),encoding="utf-8")
    applied=mod.apply_cross_wave_exploration_parents(
        stage2,reg2,carry,["demo"],target_wave=2
    )
    assert applied==["demo"],applied
    merged=json.loads(reg2.read_text(encoding="utf-8"))["candidates"][0]
    assert merged["key"]=="published:demo",merged
    assert merged["local_path"]==str(rel),merged
    assert (stage2/rel).read_bytes()==payload
    cross=merged["brain_cross_wave_exploration_parent"]
    assert cross["sourceWave"]==1 and cross["targetWave"]==2,cross
    assert cross["sandboxOnly"] is True and cross["publicationAuthority"] is False,cross
    assert cross["requiresBaselineRetest"] is True,cross
    assert "provider_base_change_authorized" not in merged

    # Regression from actual 67movies Fast 48048881191: wave 2 legitimately
    # retested a player-frontier child, but wave 3 silently overlaid that same
    # source child again during a separate Brain strategy rotation. Reapply
    # after the one retest must leave the fresh published bytes/registry intact.
    stage3=root/"wave-3"/"stage"
    (stage3/fresh_rel).parent.mkdir(parents=True,exist_ok=True)
    (stage3/fresh_rel).write_bytes(fresh)
    reg3=stage3/"candidates.json"
    original_registry={
        "candidates":[{
            "key":"published:demo",
            "canonical_id":"demo",
            "local_path":str(fresh_rel),
            "sha256":mod.hashlib.sha256(fresh).hexdigest(),
        }]
    }
    reg3.write_text(json.dumps(original_registry),encoding="utf-8")
    initial_registry=reg3.read_bytes()
    assert mod.apply_cross_wave_exploration_parents(
        stage3,reg3,carry,["demo"],target_wave=3,
        already_replayed={f"demo:{digest}"},
    )==[]
    assert reg3.read_bytes()==initial_registry
    assert (stage3/fresh_rel).read_bytes()==fresh
    assert not (stage3/rel).exists()

    # A new source-observed player child is distinct from an old tested SHA.
    from copy import deepcopy
    changed=deepcopy(carry)
    payload2=b"// second distinct, source-observed player child\n"
    digest2=mod.hashlib.sha256(payload2).hexdigest()
    child2=changed["demo"]["candidate"]
    child2["sha256"]=digest2
    child2["brain_cross_wave_exploration_parent"]["sourceWave"]=2
    child2["brain_cross_wave_exploration_parent"]["causalSuccessor"]={
        "profile":"external_player_script_request_bootstrap_v1",
        "sourceChildSha256":digest2, "identitySafe":True,
        "proofAuthority":False, "publicationAuthority":False,
    }
    changed["demo"]["bytes"]=payload2
    once={f"demo:{digest}"}
    assert mod.replayable_next_wave_parents(
        {"demo"},changed,once,wave=2,max_waves=4,
        budget_remaining_seconds=600,min_start_batch_seconds=120,
    )=={"demo"}, "a distinct causal child must be replayable once"
    stage4=root/"wave-4"/"stage"
    (stage4/fresh_rel).parent.mkdir(parents=True,exist_ok=True)
    (stage4/fresh_rel).write_bytes(fresh)
    reg4=stage4/"candidates.json"
    reg4.write_text(json.dumps(original_registry),encoding="utf-8")
    assert mod.apply_cross_wave_exploration_parents(
        stage4,reg4,changed,["demo"],target_wave=3,already_replayed=once,
    )==["demo"]
    assert (stage4/rel).read_bytes()==payload2
    twice={f"demo:{digest}",f"demo:{digest2}"}
    assert mod.replayable_next_wave_parents(
        {"demo"},changed,twice,wave=2,max_waves=4,
        budget_remaining_seconds=600,min_start_batch_seconds=120,
    )==set(), "identical child must not replay"
    third=deepcopy(changed)
    payload3=b"// third candidate\n"
    digest3=mod.hashlib.sha256(payload3).hexdigest()
    third["demo"]["candidate"]["sha256"]=digest3
    third["demo"]["candidate"]["brain_cross_wave_exploration_parent"]["causalSuccessor"]["sourceChildSha256"]=digest3
    third["demo"]["bytes"]=payload3
    assert mod.replayable_next_wave_parents(
        {"demo"},third,twice,wave=2,max_waves=4,
        budget_remaining_seconds=600,min_start_batch_seconds=120,
    )==set(), "strict two-distinct-children cap"
    invalid=deepcopy(changed)
    del invalid["demo"]["candidate"]["brain_cross_wave_exploration_parent"]["causalSuccessor"]
    assert mod.replayable_next_wave_parents(
        {"demo"},invalid,once,wave=2,max_waves=4,
        budget_remaining_seconds=600,min_start_batch_seconds=120,
    )==set(), "no second replay without an exact causal successor"

    # The replay gate must be called from the real orchestration, not just
    # tested as an optional utility argument.
    assert "already_replayed=sandbox_exploration_replayed" in SCRIPT.read_text(encoding="utf-8")


    # A real Corsflix Fast wave captured an exact player-frontier child and
    # simultaneously marked the provider for Learning. That must get one
    # bounded retest when a caller-provided next wave actually exists.
    scheduled=mod.replayable_next_wave_parents(
        {"demo"},carry,set(),wave=1,max_waves=3,
        budget_remaining_seconds=600,min_start_batch_seconds=120,
    )
    assert scheduled=={"demo"},scheduled
    # Real Primewire Fast 48041565889 captured a player child in wave 1,
    # then spent wave 2 on an unvisited Corsflix representative. It was
    # NOT "deferred" in wave 1. Captured != already replayed: the actual
    # caller must schedule it independent of the deferred set.
    deferred=set()
    assert deferred==set() and set(carry)=={"demo"}
    outstanding=mod.replayable_next_wave_parents(
        set(carry),carry,set(),wave=2,max_waves=3,
        budget_remaining_seconds=600,min_start_batch_seconds=120,
    )
    assert outstanding=={"demo"},outstanding
    assert mod.repeated_wave_no_frontier(
        wave=2,remaining_count=2,unvisited_provider_count=0,
        accepted_count=0,exploration_progress_count=0,
        advisor_rotation_pending=False,observation_complete=True,
    ) is True, "without exact pending child this is a genuine stall"
    assert mod.replayable_next_wave_parents(
        set(carry),carry,{f"demo:{digest}"},wave=2,max_waves=3,
        budget_remaining_seconds=600,min_start_batch_seconds=120,
    )==set(), "already replayed child cannot defeat a genuine stall"
    assert mod.replayable_next_wave_parents(
        {"demo"},carry,set(),wave=3,max_waves=3,
        budget_remaining_seconds=600,min_start_batch_seconds=120,
    )==set(), "strict wave cap may not be extended"
    assert mod.replayable_next_wave_parents(
        {"demo"},carry,set(),wave=1,max_waves=3,
        budget_remaining_seconds=119,min_start_batch_seconds=120,
    )==set(), "insufficient next-wave budget"
    assert mod.replayable_next_wave_parents(
        {"demo"},carry,{f"demo:{digest}"},wave=1,max_waves=3,
        budget_remaining_seconds=600,min_start_batch_seconds=120,
    )==set(), "one exact child may not replay indefinitely"
    assert mod.replayable_next_wave_parents(
        {"unrelated"},carry,set(),wave=1,max_waves=3,
        budget_remaining_seconds=600,min_start_batch_seconds=120,
    )==set(), "another provider's child cannot grant replay"
    from copy import deepcopy
    for tamper in ("sha256","productionAccepted","publicationAuthority","sandboxOnly","requiresBaselineRetest"):
        forged=deepcopy(carry)
        child=forged["demo"]["candidate"]
        if tamper=="sha256": child["sha256"]="0"*64
        elif tamper=="productionAccepted": child["brain_exploration_parent"]["productionAccepted"]=True
        else: child["brain_cross_wave_exploration_parent"][tamper]=(False if tamper in {"sandboxOnly","requiresBaselineRetest"} else True)
        assert mod.replayable_next_wave_parents(
            {"demo"},forged,set(),wave=1,max_waves=3,
            budget_remaining_seconds=600,min_start_batch_seconds=120,
        )==set(),tamper

    # Path escape can never become a cross-wave sandbox parent.
    escaped=stage1/"escaped.json"
    escaped.write_text(json.dumps({"candidates":[{
        "key":"published:bad",
        "canonical_id":"bad",
        "local_path":"../outside.js",
        "sha256":"0"*64,
        "brain_exploration_parent":{"productionAccepted":False},
    }]}),encoding="utf-8")
    assert mod.capture_cross_wave_exploration_parents(
        stage1,escaped,{"bad"},source_wave=1
    )=={}

# The top-level orchestration must give a byte-verified pending retest
# precedence over the generic no-progress stop. Its exact source guard
# continues to require wave, time, SHA and one-hop budgets.
source_text=SCRIPT.read_text(encoding="utf-8")
assert "set(captured_carryover), captured_carryover, sandbox_exploration_replayed" in source_text
assert "FIELD_PROVIDER_BRAIN_EXACT_PARENT_RETEST_ROTATION" in source_text
assert source_text.index("elif exact_parent_retest_pending:") < source_text.index("elif stalled_frontier:")

# At 600-1000+ providers, Fast Repair must learn breadth-first by causal
# family instead of spending the first wave on every sibling.
with tempfile.TemporaryDirectory() as tmp:
    old_status,old_plan,old_memory,old_overrides,old_policy=(
        mod.STATUS,mod.BATCH_PLAN,mod.REPAIR_MEMORY,mod.OVERRIDES,mod.BRAIN_POLICY
    )
    try:
        mod.STATUS=Path(tmp)/"status.json"
        mod.BATCH_PLAN=Path(tmp)/"plan.json"
        mod.REPAIR_MEMORY=Path(tmp)/"memory.json"
        mod.OVERRIDES=Path(tmp)/"overrides.json"
        mod.BRAIN_POLICY=Path(tmp)/"policy.json"
        mod.STATUS.write_text(json.dumps({
            "runId":"scale-r1",
            "providers":[
                {"provider":"a","status":"PROVIDER NETWORK BLOCKED","evidenceDepth":["movie=none"]},
                {"provider":"b","status":"CHAIN REACHED","evidenceDepth":["movie=chain_reached"]},
                {"provider":"c","status":"CANDIDATE OK","evidenceDepth":["movie=lookup_only"]},
                {"provider":"d","status":"REGRESSION PROVIDER","evidenceDepth":["tv=chain_reached"]},
                {"provider":"e","status":"NO PROOF","evidenceDepth":["tv=lookup_only"]},
                {"provider":"solo","status":"NO PROOF","evidenceDepth":["anime=lookup_only"]},
            ],
            "repairQueue":["a","b","c","d","e","solo"],
        }),encoding="utf-8")
        mod.BATCH_PLAN.write_text(json.dumps({
            "sourceRunId":"scale-r1",
            "groups":[
                {"groupId":"family-html","repairScope":"terminal-extraction","capabilityStrategy":"html_scraper","providers":["a","b","c"]},
                {"groupId":"family-mixed","repairScope":"transport","capabilityStrategy":"mixed_embed_resolver","providers":["d","e"]},
            ],
        }),encoding="utf-8")
        mod.REPAIR_MEMORY.write_text(json.dumps({"entries":[]}),encoding="utf-8")
        policy={
            "skillMaturity":{"trustedSuccesses":3,"trustedProviders":2,"minimumConfidence":0.8},
            "production":{"learnedSkillTransferPolicy":{
                "maturity":"trusted","minimumConfidence":0.8,"minimumDistinctProviders":2
            }},
        }
        mod.BRAIN_POLICY.write_text(json.dumps(policy),encoding="utf-8")
        mod.OVERRIDES.write_text(json.dumps({"runtime_repair":{"learned_skills":{}}}),encoding="utf-8")

        frontier=mod.repair_wave_frontier(["a","b","c","d","e","solo"])
        assert frontier["providers"]==["c","d","solo"],frontier
        assert set(frontier["deferred"])=={"a","b","e"},frontier
        assert set(frontier["frontierFamilies"])=={
            "family-html","family-mixed","provider-local:solo"
        },frontier
        assert frontier["fanoutFamilies"]==[],frontier

        # A previous wave's unproductive representative cannot starve
        # a never-executed sibling, even if the representative is pinned for
        # an advisor/evolved continuation. One oracle per untrusted family.
        rotated=mod.repair_wave_frontier(
            ["a","b","c","d","e","solo"],
            visited_in_run={"c","d","solo"},
            trusted_family_keys=set(),
        )
        assert rotated["providers"]==["b","e","solo"],rotated
        assert set(rotated["deferred"])=={"a","c","d"},rotated
        assert rotated["fanoutFamilies"]==[],rotated
        pinned_rotated=mod.repair_wave_frontier(
            ["a","b","c","d","e","solo"],
            visited_in_run={"c","d","solo"},
            pinned={"c"},
            trusted_family_keys=set(),
        )
        assert pinned_rotated["providers"]==["b","e","solo"],pinned_rotated
        assert "family-html" in pinned_rotated["frontierFamilies"],pinned_rotated
        assert "c" in pinned_rotated["deferred"],pinned_rotated

        # A newly pinned, never-executed provider still has real priority.
        fresh_pinned=mod.repair_wave_frontier(
            ["a","b","c","d","e","solo"],
            visited_in_run={"c","d","solo"},
            pinned={"a","c"},
            trusted_family_keys=set(),
        )
        assert fresh_pinned["providers"]==["a","e","solo"],fresh_pinned
        assert "family-html" in fresh_pinned["pinnedFamilies"],fresh_pinned
        # Once the family is entirely visited, resume bounded retries.
        all_visited_pinned=mod.repair_wave_frontier(
            ["a","b","c","d","e","solo"],
            visited_in_run={"a","b","c","d","e","solo"},
            pinned={"c"},
            trusted_family_keys=set(),
        )
        assert all_visited_pinned["providers"]==["c","d","solo"],all_visited_pinned

        # Exact failure signature: wave 1 explores c, while a previously
        # successful continuation pins c on wave 2. A two-wave cap must not
        # cause the unvisited b to disappear from coverage.
        same_family_multi=mod.repair_wave_frontier(
            ["b","c"],
            visited_in_run={"c"},
            pinned={"c"},
            trusted_family_keys=set(),
        )
        assert same_family_multi["providers"]==["b"],same_family_multi
        assert same_family_multi["deferred"]==["c"],same_family_multi

        # Real 49239751770: explicitly targeted Primewire and Corsflix were
        # placed in waves 1 and 2, respectively. Neither executed its
        # source-pinned player-script successor with --strict-wave-cap 2.
        # The tiny explicit cohort must be observed in wave 1, leaving
        # wave 2 for the *exact* explored children, without family fanout.
        packed=mod.pack_explicit_small_causal_cohort(
            mod.repair_wave_frontier(["b","c"],trusted_family_keys=set()),
            ["b","c"],["c","b"],
            wave=1,max_waves=2,strict_wave_cap=True,batch_size=48,
        )
        assert packed["providers"]==["c","b"],packed
        assert packed["deferred"]==[] and packed["explicitCohortPacked"] is True,packed
        replay=mod.repair_wave_frontier(
            ["b","c"],visited_in_run={"b","c"},
            pinned={"b","c"},trusted_family_keys=set(),
        )
        assert set(replay["providers"])=={"b","c"},replay
        assert replay["deferred"]==[],replay
        for changes in (
            {"wave":2}, {"max_waves":1}, {"strict_wave_cap":False},
            {"batch_size":1}, {"requested":["c"]},
            {"remaining":["a","b","c","d","e","solo"],
             "requested":["a","b","c","d","e","solo"]},
        ):
            kwargs={"wave":1,"max_waves":2,"strict_wave_cap":True,"batch_size":48}
            kwargs.update({k:v for k,v in changes.items() if k not in {"remaining","requested"}})
            test_remaining=changes.get("remaining",["b","c"])
            test_requested=changes.get("requested",["b","c"])
            baseline=mod.repair_wave_frontier(test_remaining,trusted_family_keys=set())
            rejected=mod.pack_explicit_small_causal_cohort(
                baseline,test_remaining,test_requested,**kwargs,
            )
            assert rejected is baseline,(changes,rejected)


        # The 44-provider audit must cover each five-provider chunk in wave 1,
        # then spend the second wave ONLY on the generated causal successor.
        # A recorded HTTP route is not permission to repeat a nonprogressing
        # whole batch, nor evidence of playable media.
        five=["a","b","c","d","e"]
        representative={
            "providers":["a","d"],
            "deferred":["b","c","e"],
            "frontierFamilies":["search-a","terminal-d"],
            "fanoutFamilies":[],
            "pinnedFamilies":[],
        }
        baseline=mod.pack_explicit_small_causal_cohort(
            representative,five,five,
            wave=1,max_waves=2,strict_wave_cap=True,batch_size=5,
        )
        assert baseline is representative,baseline
        fully_scanned=mod.pack_explicit_small_causal_cohort(
            representative,five,five,
            wave=1,max_waves=2,strict_wave_cap=True,batch_size=5,
            focused_audit=True,
        )
        assert set(fully_scanned["providers"])==set(five),fully_scanned
        assert fully_scanned["deferred"]==[],fully_scanned
        # Only b reached an exact executable child. c has a genuinely new
        # advisor strategy. d/e have no new causal work and go to Learning.
        next_batch,deferred=mod.focused_audit_followup(
            five,set(five),{"b"},{"c"},set(),enabled=True,
        )
        assert next_batch==["b","c"] and deferred=={"a","d","e"},(next_batch,deferred)
        normal,deferred=mod.focused_audit_followup(
            five,set(five),{"b"},{"c"},set(),enabled=False,
        )
        assert normal==five and deferred==set(),(normal,deferred)
        # A wave interrupted before covering e must preserve that unvisited
        # provider rather than fabricating a Learning failure.
        interrupted,deferred=mod.focused_audit_followup(
            five,{"a","b","c","d"},{"b"},set(),set(),enabled=True,
        )
        assert interrupted==["b","e"] and deferred=={"a","c","d"},(interrupted,deferred)
        no_progress,deferred=mod.focused_audit_followup(
            five,set(five),set(),set(),set(),enabled=True,
        )
        assert no_progress==[] and deferred==set(five),(no_progress,deferred)

        # Real #49509685019: a ten-provider, one-wave *explicit* Fast
        # cohort previously observed only seven because untrusted siblings
        # were omitted by the representative-only family frontier. Every
        # requested member must now receive an independent first-wave probe.
        # This is NOT a learned strategy transfer or playback claim.
        requested_ten=[f"explicit-{i}" for i in range(10)]
        representative_only={
            "providers":[requested_ten[0],requested_ten[5]],
            "deferred":[name for name in requested_ten
                        if name not in {requested_ten[0],requested_ten[5]}],
            "frontierFamilies":["family-a","family-b"],
            "fanoutFamilies":[],
            "pinnedFamilies":[],
        }
        expanded=mod.pack_explicit_single_wave_cohort(
            representative_only, requested_ten, list(reversed(requested_ten)),
            wave=1,max_waves=1,strict_wave_cap=True,batch_size=48,
        )
        assert len(expanded["providers"])==10,expanded
        assert set(expanded["providers"])==set(requested_ten),expanded
        assert expanded["providers"][:2]==representative_only["providers"],expanded
        assert expanded["deferred"]==[],expanded
        assert expanded["singleWaveIndependentCoverage"] is True,expanded
        assert expanded["fanoutFamilies"]==[],expanded
        assert expanded["explicitCohortPacked"] is True,expanded
        for changes in (
            {"wave":2}, {"max_waves":2}, {"strict_wave_cap":False},
            {"batch_size":4},
            {"requested":requested_ten[:-1]},
            {"remaining":requested_ten+["eleventh"]},
            {"remaining":requested_ten+["eleventh"],
             "requested":requested_ten+["eleventh"]},
        ):
            kwargs={"wave":1,"max_waves":1,
                    "strict_wave_cap":True,"batch_size":48}
            kwargs.update({k:v for k,v in changes.items()
                           if k not in {"remaining","requested"}})
            rejected=mod.pack_explicit_single_wave_cohort(
                representative_only,
                changes.get("remaining",requested_ten),
                changes.get("requested",requested_ten),**kwargs,
            )
            assert rejected is representative_only,(changes,rejected)
        assert source_text.count(
            "frontier = pack_explicit_single_wave_cohort("
        )==1



        trusted={
            "runtime_repair":{"learned_skills":{
                "media:parser":{
                    "validated":True,
                    "maturity":"trusted",
                    "confidence":1.0,
                    "successCount":3,
                    "providers":["p1","p2"],
                    "failureClass":"media_extraction_gap",
                    "capabilityStrategies":["html_scraper"],
                }
            }}
        }
        assert mod.trusted_transfer_capability_strategies(
            trusted,policy
        )=={"html-scraper"}
        assert mod.trusted_transfer_family_keys(
            trusted,policy
        )=={("html-scraper","terminal-media")}

        fanout=mod.repair_wave_frontier(
            ["a","b","c","d","e","solo"],
            trusted_family_keys={("html-scraper","terminal-media")},
        )
        assert set(fanout["providers"])=={"a","b","c","d","solo"},fanout
        assert fanout["deferred"]==["e"],fanout
        assert fanout["fanoutFamilies"]==["family-html"],fanout


        # Same capability trust from terminal-media must NOT fan out a transport
        # family; capability equality alone is not causal transfer authority.
        wrong_cause=mod.repair_wave_frontier(
            ["d","e"],
            trusted_family_keys={("mixed-embed-resolver","terminal-media")},
        )
        assert wrong_cause["providers"]==["d"],wrong_cause
        assert wrong_cause["deferred"]==["e"],wrong_cause
        assert wrong_cause["fanoutFamilies"]==[],wrong_cause


        # Exact-current Learning depth is scheduling evidence: within a family,
        # prefer a sibling that already reached player over a shallower census
        # representative. CANDIDATE OK still remains globally first.
        causal_first=mod.repair_wave_frontier(
            ["d","e"],
            trusted_family_keys=set(),
            causal_depth={"d":5,"e":1},
        )
        assert causal_first["providers"]==["e"],causal_first
        assert causal_first["deferred"]==["d"],causal_first

        pinned_memory={
            "entries":[
                {
                    "providerId":"e",
                    "executionObserved":True,
                    "causalExerciseObserved":True,
                    "lastOutcome":"rejected",
                    "parentArtifactSha256":"a"*64,
                    "networkExecutionSummary":{"deepestStage":"player"},
                },
                {
                    "providerId":"d",
                    "executionObserved":True,
                    "causalExerciseObserved":True,
                    "lastOutcome":"rejected",
                    "parentArtifactSha256":"b"*64,
                    "networkExecutionSummary":{"deepestStage":"detail"},
                },
            ]
        }
        exact_depth=mod.provider_causal_frontier_rank_map(
            {"d","e"},
            memory=pinned_memory,
            artifact_sha256={"d":"c"*64,"e":"a"*64},
        )
        assert exact_depth=={"e":1},exact_depth
        stale_depth=mod.provider_causal_frontier_rank_map(
            {"e"},
            memory=pinned_memory,
            artifact_sha256={"e":"f"*64},
        )
        assert stale_depth=={},stale_depth

        # A current published-byte Retest provides a causal identity prior
        # without granting playback, fanout or provider mutation authority.
        current_retest = {
            "schemaVersion": 1,
            "authority": "historical-exact-bundle-diagnostics-only",
            "proofAuthority": False, "publicationAuthority": False,
            "rows": [{
                "provider": "d", "providerArtifactSha256": "c" * 64,
                "sourceNiakvioSha": "f" * 40,
                "sourceCensusRunId": "123-retest",
                "lane": "movie", "status": "playable_unverified",
                "playable": 2, "verified": 0,
                "identityReasons": ["insufficient_identity_metadata", "duration_unavailable"],
                "proofAuthority": False, "publicationAuthority": False,
                "nativePlaybackAuthority": False,
            }],
        }
        merged_depth = mod.provider_causal_frontier_rank_map(
            {"d", "e"}, memory=pinned_memory,
            artifact_sha256={"d": "c" * 64, "e": "a" * 64},
            retest_history=current_retest,
        )
        assert merged_depth == {"d": 1, "e": 1}, merged_depth
        stale_retest = mod.provider_causal_frontier_rank_map(
            {"d"}, memory={"entries": []},
            artifact_sha256={"d": "b" * 64},
            retest_history=current_retest,
        )
        assert stale_retest == {}, stale_retest
        for rejected in [
            {**current_retest, "proofAuthority": True},
            {**current_retest, "authority": "native-playback-proof"},
            {**current_retest, "rows": [
                {**current_retest["rows"][0], "nativePlaybackAuthority": True}]},
            {**current_retest, "rows": [
                {**current_retest["rows"][0], "sourceCensusRunId": "invalid"}]},
            {**current_retest, "rows": [
                {**current_retest["rows"][0], "status": "playable_verified"}]},
            {**current_retest, "rows": [
                {**current_retest["rows"][0], "identityReasons": ["duration_unavailable"]}]},
        ]:
            assert mod.provider_causal_frontier_rank_map(
                {"d"}, memory={"entries": []},
                artifact_sha256={"d": "c" * 64},
                retest_history=rejected,
            ) == {}, rejected
        assert mod.provider_causal_frontier_rank_map(
            {"d"}, memory={"entries": []},
            artifact_sha256={"d": "c" * 64},
            retest_history=current_retest,
        ) == {"d": 1}

        pinned=mod.repair_wave_frontier(
            ["a","b","c","d","e"],
            pinned={"a"},
            trusted_family_keys=set(),
        )
        assert "a" in pinned["providers"],pinned
        assert "b" not in pinned["providers"] and "c" not in pinned["providers"],pinned
        assert "family-html" in pinned["pinnedFamilies"],pinned


        thousand=[f"scale-{index:04d}" for index in range(1000)]
        scale_groups=[]
        scale_rows={}
        for family_index in range(20):
            members=thousand[family_index*50:(family_index+1)*50]
            scale_groups.append({
                "groupId":f"scale-family-{family_index:02d}",
                "repairScope":"terminal-extraction",
                "capabilityStrategy":f"strategy_{family_index:02d}",
                "providers":members,
            })
            for provider in members:
                scale_rows[provider]={
                    "provider":provider,
                    "status":"CHAIN REACHED",
                    "evidenceDepth":["movie=chain_reached"],
                }
        scale_plan={"sourceRunId":"scale-r1","groups":scale_groups}
        bounded=mod.repair_wave_frontier(
            thousand,
            plan=scale_plan,
            rows=scale_rows,
            pressure={},
            trusted_family_keys=set(),
        )
        assert len(bounded["providers"])==20,bounded
        assert len(bounded["deferred"])==980,bounded
        assert len(bounded["frontierFamilies"])==20,bounded
        second_wave=mod.repair_wave_frontier(
            thousand,
            visited_in_run=set(bounded["providers"]),
            plan=scale_plan,
            rows=scale_rows,
            pressure={},
            trusted_family_keys=set(),
        )
        assert len(second_wave["providers"])==20,second_wave
        assert not (set(bounded["providers"]) & set(second_wave["providers"])),second_wave
        assert len(second_wave["fanoutFamilies"])==0,second_wave

        one_trusted=mod.repair_wave_frontier(
            thousand,
            plan=scale_plan,
            rows=scale_rows,
            pressure={},
            trusted_family_keys={("strategy-00","terminal-media")},
        )
        # One trusted 50-provider family fans out while the other 19 families
        # still contribute exactly one oracle: 50 + 19 = 69 providers.
        assert len(one_trusted["providers"])==69,len(one_trusted["providers"])
        assert len(one_trusted["deferred"])==931,len(one_trusted["deferred"])
    finally:
        mod.STATUS,mod.BATCH_PLAN,mod.REPAIR_MEMORY,mod.OVERRIDES,mod.BRAIN_POLICY=(
            old_status,old_plan,old_memory,old_overrides,old_policy
        )

assert mod.META_GAP_FAILURE_FAMILIES["candidate_replay_gap"]=="candidate-replay"
assert mod.health_concurrency_for_batch(0,1)==1
assert mod.health_concurrency_for_batch(0,3)==3
assert mod.health_concurrency_for_batch(0,4)==4
assert mod.health_concurrency_for_batch(0,6)==6
assert mod.health_concurrency_for_batch(0,8)==8
assert mod.health_concurrency_for_batch(0,48)==8
assert mod.health_concurrency_for_batch(5,48)==5
assert mod.health_concurrency_for_batch(99,48)==8

# Reporting must preserve the configured concurrency mode without referring to
# the pre-batch global variable that was removed by packed-batch scaling.


assert mod.experiment_rotation_decision(
    accepted_count=0, remaining_count=3, wave=1, max_waves=5, memory_advanced=True
)=="rotate"
assert mod.experiment_rotation_decision(
    accepted_count=0, remaining_count=3, wave=5, max_waves=5, memory_advanced=True
)=="exhausted"
assert mod.experiment_rotation_decision(
    accepted_count=0, remaining_count=3, wave=1, max_waves=5, memory_advanced=False
)=="stalled"

# UHDMovies Repair 37705963499: an advisor-planned but non-executable
# hypothesis yielded no accepted candidate, no memory advancement, and
# previously *zero* Learning debt despite reachable detail pages. The Brain
# must escalate remaining providers instead of silently dropping them.
assert mod.stalled_experiment_learning_handoff(
    ["uhdmovies", "moviebox", "blocked"],
    {"blocked"},
) == {"uhdmovies", "moviebox"}
assert mod.stalled_experiment_learning_handoff(["blocked"], {"blocked"}) == set()
source_contract = SCRIPT.read_text(encoding="utf-8")
assert "all_deferred.update(learning_handoff)" in source_contract
assert "FIELD_PROVIDER_BRAIN_STALLED_LEARNING_HANDOFF" in source_contract

assert mod.experiment_rotation_decision(
    accepted_count=1, remaining_count=3, wave=1, max_waves=5, memory_advanced=True
)=="materialize"

generic_summary={
    "plans":{
        "published:y":{
            "providerId":"y",
            "action":"probe-targeted-repair",
            "allowedProfiles":["adaptive_runtime_recovery"],
            "llmAdvisorApplied":False,
            "llmAdvisorRescue":False,
        },
        "published:advisor":{
            "providerId":"advisor",
            "action":"probe-targeted-repair",
            "allowedProfiles":["player_media_extractor_v1"],
            "llmAdvisorApplied":True,
            "llmAdvisorRescue":False,
        },
        "published:named":{
            "providerId":"named",
            "action":"probe-targeted-repair",
            "allowedProfiles":["chain_terminal_extractor_v1"],
            "llmAdvisorApplied":False,
            "llmAdvisorRescue":False,
        },
    }
}
assert mod.generic_unadvised_learning_handoff(generic_summary,[],set())=={"y"}
assert mod.generic_unadvised_learning_handoff(
    generic_summary,[{"provider":"y"}],set()
)==set()
assert mod.generic_unadvised_learning_handoff(
    generic_summary,[],{"y"}
)==set()

# Real 46673555134 cohort: a current-byte candidate classified healthy and a
# no-profile evidence plan consumed all 3 waves. Neither generated mutations.
# Send the former to source-pinned player proof, the latter to independent
# Learning, without pretending either is a repaired provider.
nonexec_plans = {
    "plans": {
        "published:healthy": {
            "providerId": "healthy", "action": "none",
            "failureClass": "healthy", "allowedProfiles": [],
        },
        "published:evidence": {
            "providerId": "evidence", "action": "collect-more-evidence",
            "failureClass": "unknown_failure", "allowedProfiles": [],
        },
        "published:empty": {
            "providerId": "empty", "action": "probe-targeted-repair",
            "failureClass": "media_extraction_gap", "allowedProfiles": [],
        },
        "published:working": {
            "providerId": "working", "action": "probe-targeted-repair",
            "failureClass": "media_extraction_gap",
            "allowedProfiles": ["document_request_contract_mining_v2"],
        },
        "published:network": {
            "providerId": "network", "action": "collect-more-evidence",
            "failureClass": "transport_blocked", "allowedProfiles": [],
        },
        "published:accepted": {
            "providerId": "accepted", "action": "none",
            "failureClass": "healthy", "allowedProfiles": [],
        },
        "published:fixed": {
            "providerId": "fixed", "action": "none",
            "failureClass": "healthy", "allowedProfiles": [],
        },
    }
}
assert mod.non_executable_plan_disposition(
    nonexec_plans, [{"provider": "accepted"}], {"fixed"}, {"network"}
) == ({"healthy"}, {"evidence", "empty"})
assert mod.non_executable_plan_disposition(
    nonexec_plans, [{"provider": "healthy"}], {"fixed"}, {"network"}
) == ({"accepted"}, {"evidence", "empty"})
assert mod.non_executable_plan_disposition(
    {"plans": {"x": {"providerId": "network", "action": "deferred_retry"}}},
    [], set(), {"network"},
) == (set(), set())
assert mod.non_executable_plan_disposition({"plans": {}}, [], set()) == (set(), set())

advisor_summary={
    "plans":{
        "published:advisor":{
            "providerId":"advisor",
            "action":"probe-targeted-repair",
            "llmAdvisorApplied":True,
            "llmAdvisorProfile":"proven_route_terminal_traversal_v1",
            "llmAdvisorExperimentFingerprint":"a"*64,
        },
        "published:future":{
            "providerId":"future",
            "action":"probe-targeted-repair",
            "llmAdvisorApplied":True,
            "llmAdvisorProfile":"proven_route_terminal_traversal_v1",
            "llmAdvisorExperimentFingerprint":"b"*64,
        },
    }
}
advisor_memory={
    "entries":[
        {
            "providerId":"advisor",
            "profile":"proven_route_terminal_traversal_v1",
            "llmAdvisorExperimentFingerprint":"a"*64,
            "executionObserved":False,
            "lastOutcome":"profile_unavailable",
            "lastReason":"planned_profile_not_applicable_to_current_bytes",
        },
        {
            "providerId":"future",
            "profile":"proven_route_terminal_traversal_v1",
            "llmAdvisorExperimentFingerprint":"c"*64,
            "executionObserved":False,
            "lastOutcome":"profile_unavailable",
            "lastReason":"planned_profile_not_applicable_to_current_bytes",
        },
    ]
}
assert mod.unexecutable_llm_advisor_handoff(
    advisor_summary,memory_payload=advisor_memory
)=={"advisor"}
legacy_memory=json.loads(json.dumps(advisor_memory))
legacy_memory["entries"][0]["executionObserved"]=True
# Even legacy contradictory flags never turn an unavailable plan into a
# genuine executed child. The Learning handoff remains necessary.
assert mod.unexecutable_llm_advisor_handoff(
    advisor_summary,memory_payload=legacy_memory
)=={"advisor"}
executed_memory=json.loads(json.dumps(advisor_memory))
executed_memory["entries"][0].update({
    "executionObserved":True,
    "lastOutcome":"rejected",
    "lastReason":"required_category_playable_proof:movie",
})
assert mod.unexecutable_llm_advisor_handoff(
    advisor_summary,memory_payload=executed_memory
)==set()
raw_accept=[
    {
        "provider":"mallu",
        "acceptedProgram":{"profile":"x"},
        "v3ProgramPersistence":{"status":"rejected","reason":"no provider-owned stream-proof recipe"},
    },
    {
        "provider":"good",
        "acceptedProgram":{"profile":"y"},
        "v3ProgramPersistence":{"status":"compiled"},
    },
    {
        "provider":"good",
        "acceptedProgram":{"profile":"y2"},
        "v3ProgramPersistence":{"status":"compiled"},
    },
]
durable=mod.durable_accepted_rows(raw_accept,{"good"})
assert [row["provider"] for row in durable]==["good"],durable
assert durable[0]["acceptedProgram"]["profile"]=="y2",durable
assert mod.durable_accepted_rows(raw_accept,set())==[]

# Real 38009526194: animevostfr had strict lab playable media but ZERO
# accepted or compiled repair program. It must feed Learning as an oracle,
# NOT trigger no-op provider rematerialization/current-byte retest.
durable_lab, lab_only=mod.classify_lab_playback_durability({"animevostfr"},set())
assert durable_lab==set() and lab_only=={"animevostfr"}
durable_lab, lab_only=mod.classify_lab_playback_durability(
    {"animevostfr","validated"}, {"validated","compiled-without-playback"}
)
assert durable_lab=={"validated"} and lab_only=={"animevostfr"}
assert mod.classify_lab_playback_durability(set(),{"compiled"})==(set(),set())
assert "materialize_targets_this_wave = set(compiled_this_wave)" in SCRIPT.read_text(encoding="utf-8")
assert "deferred_this_wave.update(lab_only_this_wave)" in SCRIPT.read_text(encoding="utf-8")
assert '"labOnlyWithoutCompiledRepairProviders": sorted(all_lab_only)' in SCRIPT.read_text(encoding="utf-8")


source_text=SCRIPT.read_text(encoding="utf-8")
for required in (
    "capture_cross_wave_exploration_parents",
    "apply_cross_wave_exploration_parents",
    "replayable_next_wave_parents",
    "FIELD_PROVIDER_BRAIN_EXACT_PARENT_RETEST_SCHEDULED",
    "FIELD_PROVIDER_BRAIN_CROSS_WAVE_EXPLORATION_APPLIED",
    "crossWaveExplorationCarryoverApplied",
    "crossWaveExplorationCarryoverCaptured",
    "same-run-sandbox-only-retested-no-publication-authority",
):
    assert required in source_text,required

with tempfile.TemporaryDirectory() as tmp:
    old_status,old_plan,old_memory=mod.STATUS,mod.BATCH_PLAN,mod.REPAIR_MEMORY
    try:
        mod.STATUS=Path(tmp)/"status.json"
        mod.BATCH_PLAN=Path(tmp)/"plan.json"
        mod.REPAIR_MEMORY=Path(tmp)/"memory.json"
        mod.REPAIR_MEMORY.write_text(json.dumps({
            "entries":[
                {"providerId":"a","failures":5,"successes":0},
                {"providerId":"c","failures":2,"successes":0},
                {"providerId":"d","failures":3,"successes":0},
            ]
        }),encoding="utf-8")
        mod.STATUS.write_text(json.dumps({
            "runId":"r1",
            "providers":[
                {"provider":"a","status":"ROUTE PROVEN"},
                {"provider":"b","status":"ROUTE PROVEN"},
                {"provider":"c","status":"CHAIN REACHED"},
                {"provider":"d","status":"PROVIDER NETWORK BLOCKED"},
                {"provider":"e","status":"FULL OK"},
            ],
            "repairQueue":["a","b","c","d"],
        }),encoding="utf-8")
        mod.BATCH_PLAN.write_text(json.dumps({
            "sourceRunId":"r1",
            "dynamicVariantProviders":["e"],
            "groups":[
                {
                    "groupId":"route-to-terminal|html_scraper",
                    "repairScope":"route-to-terminal",
                    "capabilityStrategy":"html_scraper",
                    "providers":["b","a"],
                },
                {
                    "groupId":"terminal-extraction|direct_media",
                    "repairScope":"terminal-extraction",
                    "capabilityStrategy":"direct_media",
                    "providers":["c"],
                },
            ],
        }),encoding="utf-8")
        batches=mod.repair_batches(["a","b","c","d"],48)
        assert [row["providers"] for row in batches]==[["b","a","c","d"]],batches
        assert batches[0]["groupId"]=="packed"
        assert batches[0]["repairScope"]=="mixed"
        assert [row["groupId"] for row in batches[0]["familyGroups"]]==[
            "route-to-terminal|html_scraper",
            "terminal-extraction|direct_media",
            "unplanned",
        ],batches
        bounded=mod.repair_batches(["a","b","c","d"],2)
        assert [row["providers"] for row in bounded]==[["b","a"],["c","d"]],bounded
        assert bounded[0]["groupId"]=="route-to-terminal|html_scraper"
        assert bounded[1]["groupId"]=="packed"

        regular,_,_=mod.select_targets(["e"],include_environment=False,shard_count=1,shard_index=0)
        forced,_,_=mod.select_targets(
            ["e"],include_environment=False,shard_count=1,shard_index=0,architecture_force=True
        )
        assert regular==[],regular
        assert forced==["e"],forced

        mod.BATCH_PLAN.write_text(json.dumps({
            "sourceRunId":"old",
            "dynamicVariantProviders":["e"],
            "groups":[],
        }),encoding="utf-8")
        stale=mod.repair_batches(["d","b","a","c"],2)
        assert [row["providers"] for row in stale]==[["b","c"],["d","a"]],stale
        assert all(row["groupId"]=="fallback" for row in stale)
        stale_forced,_,_=mod.select_targets(
            ["e"],include_environment=False,shard_count=1,shard_index=0,architecture_force=True
        )
        assert stale_forced==[],stale_forced
        pressure=mod.provider_attempt_pressure_map()
        assert pressure["a"]==5 and pressure["c"]==2 and pressure["d"]==3,pressure
    finally:
        mod.STATUS,mod.BATCH_PLAN,mod.REPAIR_MEMORY=old_status,old_plan,old_memory

payload={
    "providers":[
        {"provider":"a","status":"PROVIDER JS BROKEN"},
        {"provider":"b","status":"HARNESS MISMATCH"},
        {"provider":"c","status":"FULL OK"},
    ],
    "brainQueue":["a","b"],
    "repairQueue":["a"],
    "symptomaticProviders":["a","b"],
}
assert mod.census_queue(payload, include_environment=False)=={"a"}
assert mod.census_queue(payload, include_environment=True)=={"a","b"}

health={
    "results":[
        {
            "key":"published:a",
            "status":"healthy",
            "evidence":{
                "streams_playable":2,
                "identity_verified_streams":2,
                "identity_unverified_streams":0,
            },
            "tests":[{
                "fixture":{"label":"A"},
                "streams_playable":2,
                "identity_verified_streams":2,
                "identity_unverified_streams":0,
            }],
        },
        {
            "key":"published:b",
            "status":"healthy",
            "evidence":{
                "streams_playable":1,
                "identity_verified_streams":1,
                "identity_contradiction_count":1,
            },
            "tests":[{
                "fixture":{"label":"B"},
                "streams_playable":1,
                "identity_verified_streams":1,
                "identity_contradiction_count":1,
            }],
        },
        {
            "key":"published:c",
            "status":"healthy",
            "evidence":{"streams_playable":1,"identity_verified_streams":0},
            "tests":[{
                "fixture":{"label":"C"},
                "streams_playable":1,
                "identity_verified_streams":0,
                "identity_unverified_streams":1,
            }],
        },
    ]
}
assert mod.fixed_providers(health)=={"a", "c"}

repair={
    "rounds":[
        {"accepted":[
            {
                "parent_key":"published:a",
                "profile":"adaptive_runtime_recovery",
                "reason":"strict_playable_stream_improvement",
                "status_before":"no_streams",
                "status_after":"healthy",
                "streams_playable_before":0,
                "streams_playable_after":2,
            }
        ]}
    ]
}
accepted=mod.accepted_rows(repair)
assert accepted[0]["provider"]=="a"
assert accepted[0]["acceptedProgram"]=={}, accepted
assert accepted[0]["playableAfter"]==2

diagnostics=mod.sanitized_brain_attempts({
    "rounds":[
        {"round":1,"attempts":[
            {"parent_key":"published:moviesmod","profile":"route_transition_graph_v13",
             "status":"generated","reason":"","parent_sha256":"a"*64,"repair_sha256":"b"*64},
            {"parent_key":"published:animekai","profile":"html_class_token_exact_v1",
             "status":"not_generated","reason":"profile_unavailable:https://secret.example/path?token=secret",
             "repair_sha256":"malformed_url_here"},
        ],"rejected":[
            {"parent_key":"published:moviesmod","profile":"route_transition_graph_v13",
             "status":"no_streams","reason":"required_category_playable_proof:movie,tv"},
        ],"exploration_progress":[
            {"parent_key":"published:moviesmod","profile":"route_transition_graph_v13",
             "reason":"sandbox_diagnostic_progress:provider-frontier:player"},
        ]},
    ],
})
assert len(diagnostics)==4,diagnostics
assert diagnostics[0]=={
    "provider":"moviesmod","round":1,"phase":"attempts",
    "profile":"route_transition_graph_v13","status":"generated","reasonCode":"",
    "parentSha256":"a"*64,"repairSha256":"b"*64,
},diagnostics
assert diagnostics[1]["reasonCode"]=="profile_unavailable",diagnostics
assert diagnostics[1]["repairSha256"]=="",diagnostics
assert diagnostics[2]["repairSha256"]=="",diagnostics
assert diagnostics[2]["reasonCode"]=="required_category_playable_proof",diagnostics
assert diagnostics[3]["reasonCode"]=="sandbox_diagnostic_progress",diagnostics
assert "secret" not in json.dumps(diagnostics)
assert "http" not in json.dumps(diagnostics)
assert mod.sanitized_brain({"rounds":[]})["attemptDiagnostics"]==[]

brain_summary=mod.sanitized_brain({
    "brain":{
        "plans":{
            "published:a":{
                "providerId":"a",
                "parentArtifactSha256":"a"*64,
                "parentAuthority":"published-exact-current-bytes",
                "failureClass":"route_proven_gap",
                "derivedFailureClass":"route_proven_gap",
                "signature":"sig",
                "action":"deferred_retry",
                "exitReason":"experiment_variants_exhausted",
                "repairScope":"deferred",
                "repairType":"experiment_strategy_exhausted",
                "learningDisposition":"queue_new_strategy_after_variant_exhaustion",
                "experimentVariant":4,
                "experimentVariantCount":5,
                "experimentExhausted":True,
                "negativeMemoryMatches":4,
                "llmAdvisorApplied":True,
                "llmAdvisorProfile":"proven_route_terminal_traversal_v1",
                "llmAdvisorSourceFailureClass":"route_proven_gap",
                "llmAdvisorFailureCompatibility":"exact",
                "llmAdvisorExperimentFingerprint":"d"*64,
                "llmAdvisorExperiment":{"maxDepth":5},
                "allowedProfiles":[],
                "hypotheses":[],
            }
        }
    }
})
plan=brain_summary["plans"]["published:a"]
assert plan["experimentExhausted"] is True,plan
assert plan["parentArtifactSha256"]=="a"*64,plan
assert plan["parentAuthority"]=="published-exact-current-bytes",plan
assert plan["derivedFailureClass"]=="route_proven_gap",plan
assert plan["repairScope"]=="deferred",plan
assert plan["exitReason"]=="experiment_variants_exhausted",plan
assert plan["llmAdvisorExperimentFingerprint"]=="d"*64,plan
assert plan["llmAdvisorExperiment"]["maxDepth"]==5,plan
assert plan["llmAdvisorFailureCompatibility"]=="exact",plan

# A real search->player JSON frontier must become one sanitized causal handoff.
# If the proposed follow-up itself already executed in the same Deep report,
# that handoff is suppressed instead of replayed.
causal_event={
    "parent_key":"published:demo",
    "profile":"search_contract_inference_v1",
    "brain_plan":{"failureClass":"search_gap"},
    "reason":"sandbox_diagnostic_progress:provider-frontier:player",
    "exploration_reason":"sandbox_diagnostic_progress:provider-frontier:player",
    "network_execution":{
        "providerRequestCount":12,"successfulProviderRequestCount":12,
        "networkFailureCount":0,"statusBuckets":{"2xx":12,"4xx":0},
        "responseKinds":["json"],"deepestStage":"player",
        "successfulPlayerResponseCount":5,"playerResponseKinds":["json"],
        "playerResponseFields":[
            "$:array","$[].servers:array","$[].servers[].embed:string",
            "$[].token:string",
        ],
    },
    "network_execution_delta":{
        "providerRequestDelta":5,"successfulProviderRequestDelta":5,
        "statusBucketDelta":{"2xx":5,"4xx":0},
        "parentDeepestStage":"search","candidateDeepestStage":"player",
        "stageRankDelta":2,"stageAdvanced":True,
        "newStages":["player"],"newResponseKinds":["json"],
        "successfulPlayerResponseDelta":5,"newPlayerResponseKinds":["json"],
        "newPlayerResponseFields":[
            "$[].servers[].embed:string","$[].session:string",
        ],
    },
}
causal_report={"rounds":[{"round":1,"exploration_progress":[causal_event]}]}
causal=mod.sanitized_brain(causal_report)["learningPreferredHandoffs"]
assert causal["demo"]["profile"]=="media_response_shape_inference_v1",causal
assert causal["demo"]["failureClass"]=="media_extraction_gap",causal
assert causal["demo"]["deepestStage"]=="player",causal
assert causal["demo"]["providerRequestDelta"]==5,causal
assert causal["demo"]["successfulPlayerResponseCount"]==5,causal
assert causal["demo"]["playerResponseKinds"]==["json"],causal
assert causal["demo"]["playerResponseFields"]==[
    "$:array","$[].servers:array","$[].servers[].embed:string",
],causal
assert causal["demo"]["newPlayerResponseFields"]==["$[].servers[].embed:string"],causal
assert causal["demo"]["proofAuthority"] is False and causal["demo"]["publicationAuthority"] is False
assert "http" not in json.dumps(causal).casefold()
html_player_event={
    **causal_event,
    "parent_key":"published:html-demo",
    "network_execution":{
        **causal_event["network_execution"],
        "responseKinds":["html","json"],
        "playerResponseKinds":["html"],
        "playerResponseFields":[],
    },
    "network_execution_delta":{
        **causal_event["network_execution_delta"],
        "newPlayerResponseKinds":["html"],
        "newPlayerResponseFields":[],
    },
}
html_causal=mod.sanitized_brain({"rounds":[{"round":1,"exploration_progress":[html_player_event]}]})["learningPreferredHandoffs"]
assert html_causal["html-demo"]["profile"]=="document_request_contract_mining_v2",html_causal
already_executed={
    **causal_report,
    "rounds":[{
        "round":1,
        "exploration_progress":[causal_event],
        "rejected":[{
            "parent_key":"published:demo",
            "profile":"media_response_shape_inference_v1",
            "brain_plan":{"failureClass":"media_extraction_gap"},
            "reason":"safety_gate:no_playable_proof",
            "network_execution":{},
            "network_execution_delta":{},
        }],
    }],
}
assert mod.sanitized_brain(already_executed)["learningPreferredHandoffs"]=={}
waves=[{"batches":[{"brain":mod.sanitized_brain(causal_report)}]}]
assert mod.aggregate_learning_preferred_handoffs(waves)["demo"]["profile"]=="media_response_shape_inference_v1"
waves.append({"batches":[{"brain":mod.sanitized_brain(already_executed)}]})
assert mod.aggregate_learning_preferred_handoffs(waves)=={}

with tempfile.TemporaryDirectory() as tmp:
    old_memory,old_policy=mod.REPAIR_MEMORY,mod.BRAIN_POLICY
    try:
        mod.REPAIR_MEMORY=Path(tmp)/"memory.json"
        mod.BRAIN_POLICY=Path(tmp)/"policy.json"
        mod.BRAIN_POLICY.write_text(json.dumps({
            "production":{
                "negativeExperimentMemory":{
                    "rotateExperimentAfterFailures":1,
                    "maxVariantsPerSignature":5,
                }
            }
        }),encoding="utf-8")
        mod.REPAIR_MEMORY.write_text(json.dumps({
            "entries":[
                {
                    "providerId":"a",
                    "failureClass":"route_proven_gap",
                    "signature":"sig",
                    "profile":"adaptive_runtime_recovery",
                    "experimentVariant":variant,
                    "executionObserved":True,
                    "causalExerciseObserved":True,
                    "lastOutcome":"rejected",
                    "failures":1,
                    "consecutiveFailures":1,
                    "successes":0,
                }
                for variant in range(5)
            ]
        }),encoding="utf-8")
        just_exhausted={
            "plans":{
                "published:a":{
                    "providerId":"a",
                    "failureClass":"route_proven_gap",
                    "signature":"sig",
                    "experimentVariantCount":5,
                    "experimentExhausted":False,
                    "allowedProfiles":["adaptive_runtime_recovery"],
                }
            }
        }
        assert mod.exhausted_from_negative_memory(just_exhausted)=={"a"}
        # The same five historical failures without an executable-child
        # receipt are not proof that any current strategy was exhausted.
        unexecuted=json.loads(mod.REPAIR_MEMORY.read_text(encoding="utf-8"))
        for row in unexecuted["entries"]:
            row.pop("executionObserved")
        mod.REPAIR_MEMORY.write_text(json.dumps(unexecuted),encoding="utf-8")
        assert mod.exhausted_from_negative_memory(just_exhausted)==set()
    finally:
        mod.REPAIR_MEMORY,mod.BRAIN_POLICY=old_memory,old_policy

# A generated + rejected coded post-exhaustion Bloc is not final portfolio
# exhaustion. It must earn one bounded replan so the Node planner can choose
# the next installed Bloc from fresh negative memory. Proposals/not_generated
# rows and inventories with no alternate candidate remain closed.
evolved_summary={
    "attemptDiagnostics":[
        {
            "provider":"a","phase":"attempts","profile":"transport_request_differential_v1",
            "status":"generated","repairSha256":"a"*64,
        },
        {
            "provider":"a","phase":"rejected","profile":"transport_request_differential_v1",
            "status":"no_streams","reasonCode":"required_category_playable_proof",
        },
    ],
    "plans":{
        "published:a":{
            "providerId":"a",
            "repairType":"evolved_strategy",
            "learningDisposition":"execute_bounded_evolved_strategy",
            "strategyEscalated":True,
            "postExhaustionStrategyProfile":"transport_request_differential_v1",
            "postExhaustionCandidateProfiles":[
                "transport_request_differential_v1",
                "provider_session_bootstrap_replay_v1",
            ],
        }
    },
}
assert mod.executed_evolved_strategy_rotation_pending(evolved_summary)=={"a"}
assert mod.executed_evolved_strategy_rotation_pending({
    **evolved_summary,
    "attemptDiagnostics":[{
        **evolved_summary["attemptDiagnostics"][0],
        "status":"not_generated","repairSha256":"",
    }],
})==set()
assert mod.executed_evolved_strategy_rotation_pending({
    **evolved_summary,
    "plans":{"published:a":{
        **evolved_summary["plans"]["published:a"],
        "postExhaustionCandidateProfiles":["transport_request_differential_v1"],
    }},
})==set()

source=SCRIPT.read_text(encoding="utf-8")
assert '"healthConcurrency": health_concurrency_setting' in source
assert '"healthConcurrencyMode": "fixed" if health_concurrency_setting else "auto-per-batch"' in source
assert '"healthConcurrency": batch_concurrency' in source
assert '"healthConcurrency": concurrency' not in source
for required in (
    "run_adaptive_deep_repair.py",
    "build_brain_repair_experience.py",
    "brain-repair-experience.json",
    "stage_published.py",
    "materialize_provider_v3_one.py",
    "reconcile_targeted_provider_publication.py",
    "PROVIDER_BRAIN_INCREMENTAL_MATERIALIZATION_V1",
    "validatedRepairLearningExecuted",
    "family-batched-multi-wave-brain-repair",
    "rotating_rejected_experiment",
    "experimentMemoryAdvanced",
    "providerSpecificRules",
    "wafEnvironmentExcludedByDefault",
    "selectionSource",
    "deferredLearningProviders",
    "deferredToLearning",
    "experimentExhausted",
    "learningDisposition",
    "executed_evolved_strategy_rotation_pending",
    "FIELD_PROVIDER_BRAIN_EVOLVED_DYNAMIC_EXTENSION",
    "maxCodedPostExhaustionAttemptsPerProvider",
    "repairQueue",
    "time_budget_exhausted",
    "resumeRecommended",
    "unvisitedProviders",
    "unvisited_provider_wave_cap",
    "FIELD_PROVIDER_BRAIN_UNVISITED_WAVE_CAP",
    "provider_attempt_pressure_map",
    "PROVIDER_BRAIN_PACKED_FAMILY_BATCHES_V1",
    "FIELD_PROVIDER_BRAIN_FAMILY_FRONTIER",
    "familyFrontierScheduling",
    "trusted_transfer_capability_strategies",
    "trusted_transfer_family_keys",
    "repair_wave_frontier",
    "PROVIDER_BRAIN_BATCH_CONCURRENCY_V1",
    "PROVIDER_BRAIN_GENERIC_MISS_TO_LEARNING_V1",
    "PROVIDER_BRAIN_UNEXECUTABLE_LLM_TO_LEARNING_V1",
    "PROVIDER_BRAIN_DURABLE_ACCEPTANCE_V1",
    "rawLabAcceptedCount",
    "compileRejectedToLearning",
    "current_dynamic_completeness_queue",
    "--architecture-force",
):
    assert required in source, required

# The orchestrator is portfolio-generic: current provider names must never become
# executable repair branches.
for forbidden in (
    "4khdhub",
    "showbox",
    "allanime",
    "mallumv",
    "wookafr",
    "moviebox",
):
    assert forbidden not in source.casefold(), forbidden

print("Provider Brain repair orchestrator contract passed")

source=(ROOT/"scripts/run_provider_brain_repair.py").read_text(encoding="utf-8")
assert 'def materialize(provider_ids:' in source
assert '"--provider",\n            provider_id' in source
assert '(sys.executable, "scripts/reconcile_provider_domain_metadata.py", "--rebuild")' not in source
materialize_source = source.split("def materialize(provider_ids:", 1)[1].split("\ndef main()", 1)[0]
assert "PROVIDER_BRAIN_INCREMENTAL_MATERIALIZATION_V1" in materialize_source
assert '"scripts/materialize_provider_v3_one.py"' in materialize_source
assert '"scripts/materialize_provider_v3_all.py"' not in materialize_source
assert '"scripts/materialize_provider_base_v3_store.py"' not in materialize_source
assert materialize_source.count('"scripts/validate_published_provider_config.py"') == 1

# Current audit status must not silently remove route-positive or regressed JS.
_old_status_payload = mod.status_payload
_audit_ids = {"route-proven", "regressed", "chain", "unproved", "harness", "transport"}
mod.status_payload = lambda: {
    "repairQueue": [],
    "providers": [
        {"provider": "route-proven", "status": "ROUTE PROVEN"},
        {"provider": "regressed", "status": "REGRESSION PROVIDER"},
        {"provider": "chain", "status": "CHAIN REACHED"},
        {"provider": "unproved", "status": "NO PROOF"},
        {"provider": "harness", "status": "HARNESS MISMATCH"},
        {"provider": "transport", "status": "CLIENT TRANSPORT GAP"},
    ],
}
try:
    _admitted, _blocked, _ = mod.select_targets(
        sorted(_audit_ids), include_environment=False, shard_count=1,
        shard_index=0, source_qualified={"route-proven", "regressed"},
        current_audit_ids=_audit_ids,
    )
finally:
    mod.status_payload = _old_status_payload
assert set(_admitted) == {"route-proven", "regressed", "chain", "unproved"}, _admitted
assert not (set(_admitted) & {"harness", "transport"}), _admitted


# source_pinned_decoded_real_media_defer: generic Brain Repair must obey the
# read-only diagnostic policy for a CURRENT-byte FFmpeg-positive source, not
# treat a failing GitHub census as authority to mutate the functional JS.
with tempfile.TemporaryDirectory() as working:
    old_status = mod.STATUS
    old_plan = mod.BATCH_PLAN
    old_attestation = mod.current_readonly_ffmpeg_witnesses
    old_pressure = mod.provider_attempt_pressure_map
    try:
        mod.STATUS = Path(working) / "status.json"
        mod.BATCH_PLAN = Path(working) / "plan.json"
        mod.provider_attempt_pressure_map = lambda: {}
        current = {"runId": "real-decode-r1", "providers": []}
        allowed = {"sourceRunId": "real-decode-r1", "groups": [
            {"groupId": "source-real-ffmpeg-vs-census", "repairScope": "harness-compatibility",
             "executionPolicy": "diagnostic-only-no-provider-mutation",
             "transportSignature": "source-pinned-ffmpeg-vs-census",
             "sourcePinnedDecoderWitnesses": {"decoded": {"decodedEpisodes": 2}},
             "capabilityStrategy": "mixed_embed_resolver", "providers": ["decoded"]},
            {"groupId": "still-broken", "repairScope": "route-to-terminal",
             "executionPolicy": "batch-first", "capabilityStrategy": "html_scraper",
             "providers": ["broken"]},
        ]}
        mod.STATUS.write_text(json.dumps(current))
        mod.BATCH_PLAN.write_text(json.dumps(allowed))
        mod.current_readonly_ffmpeg_witnesses = lambda: {"decoded": {"provider": "decoded", "lane": "anime"}}
        deferred = mod.repair_batches(["decoded", "broken"], 4)
        assert [x["providers"] for x in deferred] == [["broken"]], deferred
        forced = mod.repair_batches(["decoded", "broken"], 4, architecture_force=True)
        assert set(forced[0]["providers"]) == {"decoded", "broken"}, forced
        mod.current_readonly_ffmpeg_witnesses = lambda: {}
        without_proof = mod.repair_batches(["decoded", "broken"], 4)
        assert set(without_proof[0]["providers"]) == {"decoded", "broken"}, without_proof
        mod.current_readonly_ffmpeg_witnesses = lambda: {"decoded": {"provider": "decoded"}}
        mod.STATUS.write_text(json.dumps({"runId": "newer-run", "providers": []}))
        stale_plan = mod.repair_batches(["decoded", "broken"], 4)
        assert set(stale_plan[0]["providers"]) == {"decoded", "broken"}, stale_plan
    finally:
        mod.STATUS, mod.BATCH_PLAN = old_status, old_plan
        mod.current_readonly_ffmpeg_witnesses = old_attestation
        mod.provider_attempt_pressure_map = old_pressure
print("FIELD_BRAIN_SOURCE_DECODER_READONLY_EXECUTION deferred=1 genuine_repair=1 force_allowed=true missing_attestation_never_skips=true stale_plan_never_skips=true")
