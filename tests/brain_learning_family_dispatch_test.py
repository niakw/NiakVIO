#!/usr/bin/env python3
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts"/"plan_learning_family_dispatch.py"
spec=importlib.util.spec_from_file_location("learning_family_dispatch",SCRIPT)
mod=importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(mod)

# Report remains a full structured JSON artifact; stdout is a constant,
# non-sensitive completion marker, not a string derived from provider memory.
source_tree=ast.parse(SCRIPT.read_text(encoding="utf-8"))
main_def=next(n for n in source_tree.body if isinstance(n,ast.FunctionDef)
              and n.name=="main")
prints=[node for node in ast.walk(main_def)
        if isinstance(node,ast.Call)
        and isinstance(node.func,ast.Name) and node.func.id=="print"]
assert len(prints)==1 and all(isinstance(arg,ast.Constant)
                             for arg in prints[0].args), "public log must not echo Brain selection data"
assert "metrics=plan-json" in SCRIPT.read_text(encoding="utf-8")

providers=["a","b","c","d","e","solo"]
status={
    "runId":"r1",
    "providers":[
        {"provider":"a","status":"NO PROOF","evidenceDepth":["movie=lookup_only"]},
        {"provider":"b","status":"REGRESSION PROVIDER","evidenceDepth":["movie=chain_reached"]},
        {"provider":"c","status":"CHAIN REACHED","evidenceDepth":["movie=chain_reached"]},
        {"provider":"d","status":"NO PROOF","evidenceDepth":["tv=none"]},
        {"provider":"e","status":"CANDIDATE OK","evidenceDepth":["anime=lookup_only"]},
        {"provider":"solo","status":"NO PROOF","evidenceDepth":["anime=lookup_only"]},
    ],
}
plan={
    "sourceRunId":"r1",
    "groups":[
        {
            "groupId":"terminal-extraction|mixed|runtime:mixed",
            "repairScope":"terminal-extraction",
            "capabilityStrategy":"mixed_embed_resolver",
            "runtimeFamilySignature":"mixed_embed_resolver",
            "providers":["a","b","c"],
        },
        {
            "groupId":"learning|mixed|runtime:mixed",
            "repairScope":"learning",
            "capabilityStrategy":"mixed_embed_resolver",
            "runtimeFamilySignature":"mixed_embed_resolver",
            "providers":["d","e"],
        },
    ],
}
out=mod.plan(providers,plan,status,max_cohorts=8)
assert out["batchPlanCurrent"] is True,out
assert out["familyCount"]==3,out
assert out["cohortCount"]==3,out
assert set(out["selectedProviders"])=={"b","e","solo"},out
assert set(out["deferredProviders"])=={"a","c","d"},out
assert all(row["providerFilter"].split(",")[0]==row["provider"] for row in out["cohorts"])
assert all(row["cohortProviderCount"]==len(row["cohortProviders"]) for row in out["cohorts"])
assert all(row["cohortProviderCount"]==1 for row in out["cohorts"])
assert sum(row["cohortProviderCount"] for row in out["cohorts"])==3,out
assert out["oracleOnlyCohortCount"]==3,out
assert out["validationFanoutCohortCount"]==0,out
assert out["trustedFanoutCohortCount"]==0,out
assert out["safety"]["providerMutationAuthority"] is False
assert out["safety"]["publicationAuthority"] is False

# The old planner improperly treated 5 independent sources as two proven
# families because they shared a generic runtime/zero-stream signature.
# A portfolio sweep isolates those unknown causes while retaining strict
# original eligibility and explicit maximum-worker budgets.
diverse=mod.plan(providers,plan,status,max_cohorts=8,isolate_unverified=True)
assert diverse["familyCount"]==6,diverse
assert diverse["cohortCount"]==6,diverse
assert set(diverse["selectedProviders"])==set(providers),diverse
assert diverse["deferredProviders"]==[],diverse
assert diverse["unverifiedSourceIsolatedCount"]==5,diverse
assert all(row["cohortProviderCount"]==1 for row in diverse["cohorts"]),diverse
assert all(row["sourceFamilyInheritanceAuthority"] is False
           for row in diverse["cohorts"]
           if row.get("schedulingFamilyAuthority")=="unverified-source-isolated")
assert all(row["familyTransferSuccessCount"]==0 for row in diverse["cohorts"])
assert diverse["safety"]["providerMutationAuthority"] is False
assert diverse["safety"]["publicationAuthority"] is False
bounded=mod.plan(providers,plan,status,max_cohorts=3,isolate_unverified=True)
assert bounded["cohortCount"]==3 and len(bounded["deferredProviders"])==3,bounded
assert all(row["cohortProviderCount"]==1 for row in bounded["cohorts"]),bounded


# A current Fast cohort may share a static "zero streams" signature but have
# two DISTINCT causal methods. The exact executed source-owned player document
# successor must not be postponed behind an unrelated generic chain oracle.
def causal_selection(rows):
    return {"schemaVersion": 1, "eligible": rows}

METHOD = {
    "executedCausalFailureClass": "media_extraction_gap",
    "executedCausalSourceProfile": "search_contract_inference_v1",
    "executedCausalSuccessorProfile": "document_request_contract_mining_v2",
}
coarse_family_plan = {
    "sourceRunId": "r1",
    "groups": [{
        "groupId": "terminal-extraction|mixed_embed_resolver|issue:network_zero_result|depth:chain",
        "repairScope": "terminal-extraction",
        "capabilityStrategy": "mixed_embed_resolver",
        "runtimeFamilySignature": "mixed_embed_resolver",
        "providers": ["a", "b", "c"],
    }],
}
observed_selection = causal_selection([
    {"provider": "a", "fingerprint": "a" * 64, **METHOD},
    {"provider": "b", "fingerprint": "b" * 64},
    {"provider": "c", "fingerprint": "c" * 64},
])
unsplit = mod.plan(["a", "b", "c"], coarse_family_plan, status, max_cohorts=8)
assert unsplit["familyCount"] == 1 and unsplit["cohortCount"] == 1, unsplit
split = mod.plan(
    ["a", "b", "c"], coarse_family_plan, status, max_cohorts=8,
    learning_selection=observed_selection,
)
assert split["familyCount"] == 2 and split["cohortCount"] == 2, split
assert split["sourceExecutedCausalProviderCount"] == 1, split
assert set(split["selectedProviders"]) == {"a", "b"}, split
assert split["deferredProviders"] == ["c"], split
split_causal = next(row for row in split["cohorts"] if row["provider"] == "a")
assert split_causal["causalSuccessorProfile"] == "document_request_contract_mining_v2"
assert split_causal["familyTransferMode"] == "oracle-only"
assert all(row["cohortProviderCount"] == 1 for row in split["cohorts"])

# A sibling with the *same* attested source + next executor shares one
# causal oracle: it is not independently promoted just to fill a quota.
matching = causal_selection([
    {"provider": "a", "fingerprint": "a" * 64, **METHOD},
    {"provider": "b", "fingerprint": "b" * 64, **METHOD},
    {"provider": "c", "fingerprint": "c" * 64},
])
same_method = mod.plan(
    ["a", "b", "c"], coarse_family_plan, status,
    learning_selection=matching, max_cohorts=8,
)
assert same_method["familyCount"] == 2, same_method
assert "a" in same_method["deferredProviders"] and set(same_method["selectedProviders"]) == {"b", "c"}, same_method

# Do not let unsupported/forged metadata, invalid digests or extra providers
# broaden an oracle, or let old census grouping override current authority.
for invalid in (
    {"provider": "unknown", "fingerprint": "a" * 64, **METHOD},
    {"provider": "a", "fingerprint": "INVALID", **METHOD},
    {"provider": "a", "fingerprint": "a" * 64,
     **{**METHOD, "executedCausalSuccessorProfile": "unregistered_executor_v1"}},
    {"provider": "a", "fingerprint": "a" * 64,
     **{**METHOD, "executedCausalSourceProfile": "untrusted_script_v1"}},
    {"provider": "a", "fingerprint": "a" * 64,
     **{**METHOD, "executedCausalFailureClass": "search_gap"}},
):
    rejected = mod.plan(
        ["a", "b", "c"], coarse_family_plan, status,
        learning_selection=causal_selection([invalid]),
    )
    assert rejected["familyCount"] == 1, (invalid, rejected)
assert mod.plan(
    ["a", "b", "c"], {**coarse_family_plan, "sourceRunId": "old"}, status,
    learning_selection=observed_selection,
)["sourceExecutedCausalProviderCount"] == 0
assert 'planner_args+=(--selection "$LEARNING_SELECTION")' in (
    ROOT / "scripts/dispatch_learning_family_cohorts.sh"
).read_text(encoding="utf-8")

# Bounded dispatch: even 1000 already-causally-eligible providers in 20
# independent families dispatch at most 8 family oracles in one Fast handoff.
large=[f"p{i:04d}" for i in range(1000)]
large_status={
    "runId":"scale",
    "providers":[
        {"provider":p,"status":"CHAIN REACHED","evidenceDepth":["movie=chain_reached"]}
        for p in large
    ],
}
large_plan={"sourceRunId":"scale","groups":[]}
for family in range(20):
    members=large[family*50:(family+1)*50]
    large_plan["groups"].append({
        "groupId":f"family-{family:02d}",
        "repairScope":"terminal-extraction",
        "capabilityStrategy":"mixed_embed_resolver",
        "runtimeFamilySignature":"mixed_embed_resolver",
        "providers":members,
    })
large_out=mod.plan(large,large_plan,large_status,max_cohorts=8)
assert large_out["familyCount"]==20,large_out
assert large_out["cohortCount"]==8,large_out
assert len(large_out["selectedProviders"])==8,large_out
assert len(large_out["deferredProviders"])==992,large_out
assert all(row["cohortProviderCount"]==1 for row in large_out["cohorts"]),large_out

# A later wave must not starve untouched families. Mark the first wave's eight
# oracles as recently executed in durable Learning memory: families 08..15 must
# now outrank families 00..07 even though those earlier families contain
# untested siblings. Family recency, not just member recency, owns wave fairness.
recent_memory={
    "experimentMemory":{
        "entries":[
            {
                "providerId": provider,
                "lastSeenAt": f"2026-11-28T{2 + index // 60:02d}:{index % 60:02d}:00+00:00",
            }
            for index,provider in enumerate(large_out["selectedProviders"])
        ]
    }
}
second_wave=mod.plan(
    large,
    large_plan,
    large_status,
    max_cohorts=8,
    learning_memory=recent_memory,
)
second_families={row["familyKey"] for row in second_wave["cohorts"]}
assert second_families=={f"family-{family:02d}" for family in range(8,16)},second_wave
assert second_wave["learningMemoryUsed"] is True,second_wave
assert second_wave["selectionPolicy"].startswith("least-recent-family"),second_wave

# When an already-visited family cycles back, rotate its representative instead
# of replaying the same provider forever.
all_families=mod.plan(
    large,
    large_plan,
    large_status,
    max_cohorts=16,
    learning_memory=recent_memory,
)
family0=next(row for row in all_families["cohorts"] if row["familyKey"]=="family-00")
assert family0["provider"]=="p0001",family0
assert family0["providerFilter"].split(",")[0]=="p0001",family0
assert len(family0["cohortProviders"])==1,family0
assert family0["providerLastAttemptAt"]=="",family0
assert family0["familyLastAttemptAt"],family0

# Progressive fan-out: one validated success opens only a small transfer-validation
# cohort for the exact causal family; a trusted prior may use the configured cap.
family_key="terminal-extraction|mixed|runtime:mixed"
family_hash=hashlib.sha256(family_key.encode("utf-8")).hexdigest()[:16]
validation_memory={
    "learnedSkills":{
        "synthetic-family-skill":{
            "validated":True,
            "familyPriorOnly":True,
            "familyKeyHash":family_hash,
            "capabilityStrategies":["mixed_embed_resolver"],
            "successCount":1,
            "failureCount":0,
            "confidence":1.0,
            "maturity":"experimental",
        }
    }
}
validation_out=mod.plan(
    ["a","b","c"],plan,status,max_cohorts=8,max_family_providers=8,
    learning_memory=validation_memory,
)
validation_family=validation_out["cohorts"][0]
assert validation_family["familyKey"]==family_key,validation_family
assert validation_family["familyTransferMode"]=="validation-fanout",validation_family
assert validation_family["cohortProviderCount"]==3,validation_family
assert validation_out["validationFanoutCohortCount"]==1,validation_out
# A validated family mechanism continues to propagate to compatible siblings,
# even when unverified-source isolation is enabled for unrelated providers.
validated_diverse=mod.plan(
    ["a","b","c","d","e"],plan,status,max_cohorts=8,
    learning_memory=validation_memory,isolate_unverified=True,
)
validated_group=next(r for r in validated_diverse["cohorts"]
                     if r["familyKey"]==family_key)
assert validated_group["familyTransferMode"]=="validation-fanout"
assert set(validated_group["cohortProviders"])=={"a","b","c"}
assert validated_diverse["unverifiedSourceIsolatedCount"]==2
assert validated_diverse["safety"]["publicationAuthority"] is False

trusted_memory={
    "learnedSkills":{
        "synthetic-family-skill":{
            **validation_memory["learnedSkills"]["synthetic-family-skill"],
            "successCount":3,
            "failureCount":0,
            "confidence":1.0,
            "maturity":"trusted",
        }
    }
}
trusted_large=mod.plan(
    large[:50],
    {"sourceRunId":"scale","groups":[large_plan["groups"][0]]},
    large_status,
    max_cohorts=8,
    max_family_providers=8,
    learning_memory={
        "learnedSkills":{
            "trusted-large":{
                **trusted_memory["learnedSkills"]["synthetic-family-skill"],
                "familyKeyHash":hashlib.sha256("family-00".encode("utf-8")).hexdigest()[:16],
            }
        }
    },
)
trusted_family=trusted_large["cohorts"][0]
assert trusted_family["familyTransferMode"]=="trusted-fanout",trusted_family
assert trusted_family["cohortProviderCount"]==8,trusted_family
assert trusted_large["trustedFanoutCohortCount"]==1,trusted_large

# Invalid numeric evidence cannot broaden a family cohort or abort scheduling.
for invalid in (
    {"confidence": float("nan")},
    {"confidence": float("inf")},
    {"confidence": float("-inf")},
    {"confidence": 2},
    {"confidence": -0.1},
    {"confidence": "1"},
    {"confidence": True},
    {"successCount": True},
    {"successCount": "3"},
    {"successCount": -1},
    {"failureCount": -1},
    {"failureCount": "0"},
):
    malformed = {
        "learnedSkills": {
            "invalid": {**trusted_memory["learnedSkills"]["synthetic-family-skill"], **invalid}
        }
    }
    rejected = mod.plan(["a","b","c"],plan,status,learning_memory=malformed)
    assert rejected["cohorts"][0]["familyTransferMode"] == "oracle-only", invalid
    assert rejected["cohorts"][0]["cohortProviderCount"] == 1, invalid
assert mod.validated_skill_numbers({"successCount":3,"failureCount":0,"confidence":1.0}) == (3,0,1.0)
assert mod.validated_skill_numbers({"successCount":3,"failureCount":1}) == (3,1,0.75)

# A skill for the wrong capability strategy cannot authorize sibling fan-out.
wrong_strategy={
    "learnedSkills":{
        "wrong":{
            **validation_memory["learnedSkills"]["synthetic-family-skill"],
            "capabilityStrategies":["direct_media"],
        }
    }
}
wrong_out=mod.plan(["a","b","c"],plan,status,learning_memory=wrong_strategy)
assert wrong_out["cohorts"][0]["familyTransferMode"]=="oracle-only",wrong_out
assert wrong_out["cohorts"][0]["cohortProviderCount"]==1,wrong_out

# Stale family plan has no grouping authority: each provider becomes its own
# isolated cohort instead of inheriting an obsolete sibling relationship.
stale=mod.plan(
    ["a","b"],
    {**plan,"sourceRunId":"old"},
    status,
    max_cohorts=8,
)
assert stale["batchPlanCurrent"] is False,stale
assert stale["familyCount"]==2,stale
assert set(stale["selectedProviders"])=={"a","b"},stale

# Invalid input must not expose private paths, raw bytes or payloads in errors.
with TemporaryDirectory() as directory:
    root = Path(directory)
    marker = "SYNTHETIC_PRIVATE_SENTINEL"
    for suffix, data in (
        ("array", b"[]"),
        ("malformed", b"{" + marker.encode()),
        ("encoding", b"\xff"),
        ("missing", None),
    ):
        candidate = root / f"{marker}-{suffix}.json"
        if data is not None:
            candidate.write_bytes(data)
        try:
            mod.load(candidate)
        except ValueError as exc:
            assert str(exc) == "Invalid planner input: readable UTF-8 JSON object required"
            assert marker not in str(exc)
        else:
            raise AssertionError(suffix)
    valid = root / "valid.json"
    valid.write_text('{"a":1}', encoding="utf-8")
    assert mod.load(valid) == {"a": 1}

print("Brain Learning bounded family-dispatch planner contract passed")

# FORCE must not turn a family/validation cohort into a single multi-target
# architecture run. The same scheduler selects isolated current family oracles.
family_dispatch = (ROOT / "scripts/dispatch_learning_family_cohorts.sh").read_text()
assert 'cohort_filters=("$ELIGIBLE_CSV")' not in family_dispatch
assert 'planner_args+=(--max-family-providers 1)' in family_dispatch
assert 'planner_args+=(--isolate-unverified)' in family_dispatch
assert 'invalid ISOLATE_UNVERIFIED control' in family_dispatch
assert '-f target_provider="$cohort_oracle"' in family_dispatch
assert '-f target_providers="$cohort_filter"' in family_dispatch

# The hosted CORE Gate invokes this Bash dispatcher after the Python planner.
# A missing quote in a late jq assignment previously let planner tests pass
# before the workflow died with "unexpected EOF" at the final line.
dispatch_script = ROOT / "scripts" / "dispatch_learning_family_cohorts.sh"
syntax = subprocess.run(
    ["bash", "-n", str(dispatch_script)],
    text=True, capture_output=True, check=False,
)
assert syntax.returncode == 0, syntax.stderr

# Executable two-family dispatch witness. The first representative carries an
# invalid fingerprint; it must not be sent to gh, nor abort the valid sibling.
# This intentionally exercises the actual Bash script, not a copied parser.
with TemporaryDirectory(prefix="niakvio-family-dispatch-") as directory:
    tmp = Path(directory)
    executable = tmp / "bin"
    executable.mkdir()
    for name, body in {
        "git": """#!/bin/sh
exit 1
""",
        "python": """#!/bin/sh
cat > "$RUNNER_TEMP/fast-learning-family-dispatch.json" <<'JSON'
{"cohorts":[{"providerFilter":"invalid"},{"providerFilter":"healthy"}],"deferredProviders":[]}
JSON
""",
        "gh": """#!/bin/sh
if [ "$1" = "run" ]; then exit 0; fi
if [ "$1" = "workflow" ]; then printf '%s\n' "$*" >> "$GH_MOCK_CALLS"; exit 0; fi
exit 2
""",
    }.items():
        executable_path = executable / name
        executable_path.write_text(body, encoding="utf-8")
        executable_path.chmod(0o755)
    selection = tmp / "selection.json"
    selection.write_text(json.dumps({
        "eligible": [
            {"provider": "invalid", "fingerprint": "z" * 64},
            {"provider": "healthy", "fingerprint": "a" * 64},
        ],
    }), encoding="utf-8")
    calls = tmp / "gh-calls.txt"
    env = dict(os.environ)
    env.update({
        "PATH": str(executable) + os.pathsep + os.environ["PATH"],
        "GITHUB_REPOSITORY": "niakw/NiakVIO",
        "ELIGIBLE_CSV": "invalid,healthy",
        "RUNNER_TEMP": str(tmp),
        "LEARNING_SELECTION": str(selection),
        "GH_MOCK_CALLS": str(calls),
    })
    observed = subprocess.run(
        ["bash", str(dispatch_script)],
        cwd=ROOT, env=env, text=True, capture_output=True, timeout=15,
        check=False,
    )
    assert observed.returncode == 0, observed.stderr
    assert "cohort=invalid dispatch=false reason=invalid_learning_fingerprint" in observed.stderr
    assert "cohort=healthy dispatch=true" in observed.stdout
    assert "dispatched_cohorts=1 failed_cohorts=1" in observed.stdout
    calls_text = calls.read_text(encoding="utf-8")
    assert "target_providers=healthy" in calls_text, calls_text
    assert "target_providers=invalid" not in calls_text, calls_text
