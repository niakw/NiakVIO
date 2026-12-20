#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


meta = load_module(
    "force_readiness_meta_gap",
    ROOT / "scripts/brain_layers/declarative_gap_strategy.py",
)
runtime = load_module(
    "force_readiness_runtime",
    ROOT / "scripts/adaptive_runtime/runtime_repair.py",
)
brain_runtime = load_module(
    "force_readiness_brain_runtime",
    ROOT / "scripts/brain_repair_runtime.py",
)

census = json.loads(
    (ROOT / "automation/provider-census-status.json").read_text(encoding="utf-8")
)
queue = {
    str(value or "").strip().casefold().replace("_", "-")
    for value in census.get("repairQueue") or []
    if str(value or "").strip()
}
# An empty queue is the intended terminal state after current-byte repairs or
# evidence-backed requalification. Readiness must remain green in that state;
# the separate census/publication proof gates decide whether it is legitimate.

provider_rows = {
    str(row.get("provider") or "").strip().casefold().replace("_", "-"): row
    for row in census.get("providers") or []
    if isinstance(row, dict) and str(row.get("provider") or "").strip()
}
assert queue <= set(provider_rows), sorted(queue - set(provider_rows))

# With empty negative memory, every current repair-eligible provider must map to
# an executable causal family and receive a bounded meta-gap experiment.
synthetic = meta.synthesize_rows(
    census=census,
    memory={"entries": [], "experimentMemory": {"entries": []}},
    current_sha="a" * 40,
    max_rows=max(64, len(queue)),
)
by_provider = {
    str(row.get("providerId") or "").strip().casefold().replace("_", "-"): row
    for row in synthetic
    if isinstance(row, dict)
}
# The Workflow Gate validates *correct planner behavior*, not publication
# readiness of a changing live census. Classified debt must be covered, while
# an unclassified symptom is explicitly blocked from mutation and publication.
# Never turn NO PROOF + timeout into an invented provider causal family.
missing = queue - set(by_provider)
extra = set(by_provider) - queue
unclassified = {
    provider for provider in missing
    if not meta._status_failure(provider_rows[provider])
}
classified_missing = missing - unclassified
for provider in sorted(missing):
    source = provider_rows[provider]
    print(
        "FIELD_BRAIN_FORCE_READINESS_BLOCKED " + json.dumps({
            "provider": provider,
            "status": source.get("status"),
            "issue": source.get("dominantIssue"),
            "evidenceDepth": source.get("evidenceDepth") or [],
            "reason": (
                "causal_classification_missing" if provider in unclassified
                else "classified_candidate_missing"
            ),
            "mutationAuthority": False,
            "publicationAuthority": False,
        }, sort_keys=True),
        flush=True,
    )
# A classified executable provider disappearing from the plan is a structural
# regression. An unclassified provider must instead remain blocked; the
# operational readiness report stays incomplete until new causal evidence.
assert not classified_missing and not extra, {
    "missing": sorted(missing),
    "extra": sorted(extra),
    "unclassified": sorted(unclassified),
    "classified_missing": sorted(classified_missing),
}
assert not (unclassified & set(by_provider)), "unclassified provider got an executable profile"

# Pinned negative control: no-depth timeout is an observation gap, NOT a
# transport mutation oracle. This must remain true even when the live queue
# changes and Anime-Sama is no longer present in it.
unknown_timeout = {
    "repairQueue": ["unknown-timeout"],
    "providers": [{
        "provider": "unknown-timeout",
        "status": "NO PROOF",
        "dominantIssue": "timeout",
        "evidenceDepth": ["anime=none"],
    }],
}
assert not meta._status_failure(unknown_timeout["providers"][0])
assert not meta.synthesize_rows(
    census=unknown_timeout,
    memory={"entries": [], "experimentMemory": {"entries": []}},
    current_sha="a" * 40,
    provider_artifact_sha256={"unknown-timeout": "b" * 64},
), "an unclassified timeout must not create executable provider guidance"

expected_focus = {
    "provider_transport_gap": "transport-first",
    "route_proven_gap": "proven-route-chain",
    "content_identity_gap": "content-identity",
    "chain_terminal_gap": "terminal-chain",
    "candidate_replay_gap": "candidate-replay",
}
# Classified blockers route transport-gap providers to a dedicated bounded
# runtime focus before the generic WAF/transport fallback. Keep this pinned to
# the blocker class, not only to the failure family.
expected_blocker_focus = {
    "cloudflare-challenge": "cloudflare-cleared-chain",
    "client-js-wasm": "protocol-runtime-chain",
    "site-antibot-protocol": "protocol-runtime-chain",
}

missing_runtime_families = set(meta.FAILURE_EXECUTORS) - set(runtime.CAUSAL_STRATEGY_BASES)
assert not missing_runtime_families, sorted(missing_runtime_families)

rotated_profiles = {
    profile
    for rows in meta.FAILURE_EXECUTOR_ROTATIONS.values()
    for profile, _strategy in rows
}
missing_advisor_profiles = rotated_profiles - set(brain_runtime.LLM_ADVISOR_PROFILES)
assert not missing_advisor_profiles, sorted(missing_advisor_profiles)

# Cross-layer causal precedence must be identical. A current row may be labelled
# REGRESSION PROVIDER because its latest terminal request is HTTP-failed while
# still carrying stronger chain_reached evidence. Declarative planning calls that
# a chain_terminal_gap, so adaptive runtime must not demote it to transport-first.
_original_census_path = runtime.CENSUS_STATUS_PATH
with tempfile.TemporaryDirectory(prefix="niakvio-runtime-focus-") as _tmp:
    _path = Path(_tmp) / "census.json"
    _path.write_text(json.dumps({
        "providers": [{
            "provider": "synthetic-chain-regression",
            "status": "REGRESSION PROVIDER",
            "dominantIssue": "provider_network_http_error",
            "evidenceDepth": ["anime=chain_reached"],
        }]
    }), encoding="utf-8")
    runtime.CENSUS_STATUS_PATH = _path
    _focus = runtime._census_runtime_focus("synthetic-chain-regression")
    assert _focus["focus"] == "terminal-chain", _focus
runtime.CENSUS_STATUS_PATH = _original_census_path

coverage = {}
for provider in sorted(by_provider):
    source = provider_rows[provider]
    failure = meta._status_failure(source)
    assert failure in meta.FAILURE_EXECUTORS, (provider, failure, source.get("status"), source.get("dominantIssue"))
    assert failure in runtime.CAUSAL_STRATEGY_BASES, (provider, failure)
    profile, strategy = meta.FAILURE_EXECUTORS[failure]
    generated = by_provider[provider]
    assert generated["failureClass"] == failure, (provider, generated)
    assert generated["profile"] == profile, (provider, generated)
    assert generated["strategy"] == strategy, (provider, generated)
    assert len(str(generated.get("experimentFingerprint") or "")) == 64, provider

    focus = runtime._census_runtime_focus(provider)
    depth = " ".join(
        str(value or "").casefold() for value in source.get("evidenceDepth") or []
    )
    structural = (
        str(source.get("status") or "") in {"CANDIDATE OK", "ROUTE PROVEN", "CHAIN REACHED"}
        or "chain_reached" in depth
    )
    blocker_focus = expected_blocker_focus.get(
        str(source.get("blockerClass") or "").strip().casefold()
    )
    wanted = (blocker_focus if not structural else None) or expected_focus.get(failure)
    if wanted:
        assert focus.get("focus") == wanted, (provider, failure, focus)
    coverage[provider] = {
        "status": source.get("status"),
        "issue": source.get("dominantIssue"),
        "failure": failure,
        "profile": profile,
        "focus": focus.get("focus"),
    }

# Keep all three executable causal families covered even when their current
# providers have been repaired/requalified and disappear from repairQueue.
# Requiring each family to remain present in the *live* queue would make the
# readiness gate fail precisely as the project successfully repairs providers.
required_families = {"provider_transport_gap", "route_proven_gap", "chain_terminal_gap"}
assert required_families <= set(meta.FAILURE_EXECUTORS), sorted(required_families - set(meta.FAILURE_EXECUTORS))
assert required_families <= set(runtime.CAUSAL_STRATEGY_BASES), sorted(required_families - set(runtime.CAUSAL_STRATEGY_BASES))
current_families = {row["failure"] for row in coverage.values()}
assert current_families <= set(meta.FAILURE_EXECUTORS), sorted(current_families - set(meta.FAILURE_EXECUTORS))

# A family executor is not enough: a novel runtime mechanism must have a bounded
# mutation path, isolated rematerialization and strict playable+identity proof.
bridge = (ROOT / "scripts/apply_brain_llm_force_mutations.py").read_text(encoding="utf-8")
sandbox = (ROOT / "scripts/evaluate_brain_llm_force_candidates.py").read_text(encoding="utf-8")
architecture = (ROOT / "BRAIN_REPAIR_ARCHITECTURE.md").read_text(encoding="utf-8")
for marker in (
    'scope == "provider_bloc"',
    "def _render_generated_bloc_module",
    "def _register_generated_bloc",
    "def _provider_owned_source",
):
    assert marker in bridge, marker
for marker in (
    "materialize_provider_v3_one.py",
    "accepted, reason = evaluate_pair(",
    "mechanism_family",
    "automatic_repair_identity_gate(candidate)",
    "strict runtime improvement",
):
    assert marker in sandbox, marker
assert "Brain-generated runtime Blocs" in architecture

print(
    "FIELD_BRAIN_FORCE_COHORT_CONTRACT_OK "
    f"classified={len(coverage)} unclassified_blocked={len(unclassified)} "
    f"providers_in_queue={len(queue)} families={','.join(sorted(current_families))} "
    f"full_operational_readiness={str(not unclassified).lower()} "
    "publication_authority=false"
)
for provider, row in sorted(coverage.items()):
    print(
        "FIELD_BRAIN_FORCE_READINESS "
        f"provider={provider} failure={row['failure']} "
        f"profile={row['profile']} focus={row['focus']}"
    )
