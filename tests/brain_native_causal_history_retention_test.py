#!/usr/bin/env python3
"""Causal-family-safe native TV history retention after six real provider replays.

The old 10-most-recent/provider policy silently evicted Purstream's unique
historical fetch_error upon a newer HLS READY import, breaking the real pinned
Brain transport integration gate. Preserve BOTH families without increasing
caps, replaying providers or creating proof authority.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "native_history_families",
    ROOT / "scripts/ingest_brain_android_tv_emulator.py",
)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)


def row(provider: str, fixture: str, run_id: int, *, family: str = "generic"):
    base = dict(
        provider=provider,
        providerArtifactSha256="a" * 64,
        sourceNiakvioSha="b" * 40,
        nativeRunId=str(run_id),
        fixture=fixture,
        requestType="anime",
        appSelected=True,
        nativeExtractionZeroObserved=True,
        nativeExtractionPositiveObserved=False,
        nativeRuntimeUnattributedCategories=[],
        nativeRuntimeUnattributedPhases=[],
        nativeRuntimeUnattributedHttpClasses=[],
        quickJsErrors=[],
        quickJsPhases=[],
        nativeReaderStage="not_observed",
        nativeProofDebtTasks=[],
        nativeSourceScriptShapePatterns=[],
        playerFailureClasses=[],
        playerStates=[],
        proofAuthority=False,
        publicationAuthority=False,
        nativePlaybackAuthority=False,
        providerMutationAuthority=False,
    )
    if family == "fetch":
        base.update(
            nativeRuntimeUnattributedCategories=["unclassified_runtime_error"],
            nativeRuntimeUnattributedPhases=["fetch_error"],
            quickJsPhases=["call", "result"],
        )
    elif family == "ready":
        base.update(
            nativeExtractionZeroObserved=False,
            nativeExtractionPositiveObserved=True,
            playerStates=["ready"],
            nativeReaderStage="hls_ready_identity_unverified",
        )
    return base


# Chronological newest first, archived rare fetch at the tail.
rows = [
    row("purstream", f"generic-fixture-{i}", 200 - i)
    for i in range(12)
]
fetch = row("purstream", "lucifer-2016-s01e01", 100, family="fetch")
ready = row("purstream", "interstellar-2014", 250, family="ready")
expected = [ready] + rows + [fetch]
retained = mod.retain_native_history_families(expected)
assert len(retained) == 10, retained
assert ready in retained
assert fetch in retained, "unique historical real fetch error must survive newer generic peers"
assert retained[0] == ready
assert [x["nativeRunId"] for x in retained] == sorted(
    [x["nativeRunId"] for x in retained], key=int, reverse=True)
assert len([x for x in retained if x["nativeReaderStage"] == "hls_ready_identity_unverified"]) == 1
assert len([x for x in retained if x["nativeRuntimeUnattributedPhases"] == ["fetch_error"]]) == 1

# A replay of the exact native work never duplicates its key or issues authority.
duped = mod.retain_native_history_families([ready] + expected)
assert len(duped) == 10
assert sum(x["fixture"] == ready["fixture"] for x in duped) == 1
assert all(x["proofAuthority"] is False and x["providerMutationAuthority"] is False
           for x in duped)

# Do not route a different provider's rare fetch into the Purstream family.
other = row("other-provider", "other-work", 105, family="fetch")
mixed = mod.retain_native_history_families(expected + [other])
assert len([x for x in mixed if x["provider"] == "purstream"]) == 10
assert any(x["provider"] == "other-provider" for x in mixed)

# Distinct source byte digests/runs may share causal family, but the latest
# representative of that *family* must be retained for that provider.
fresh_fetch = dict(fetch, fixture="different-lucifer", nativeRunId="251",
                   providerArtifactSha256="c" * 64)
newer = mod.retain_native_history_families([fresh_fetch] + expected)
assert fresh_fetch in newer
assert len(newer) == 10
assert fetch not in newer, "same family should prefer the newest source-run representative"
print("FIELD_NATIVE_HISTORY_CAUSAL_RETENTION old_rare_fetch_evicted=true "
      "new_rare_fetch_and_hls_ready_preserved=true bounded_provider_rows=10 "
      "no_provider_mutation=true no_native_certification=true")


# Reproduction of the real Papadustream class of failure from official
# native run 48256460354: one READY with contradictory movie identity and
# one short_media native result, both provider-owned non-empty extraction.
# 17 concurrent works supplied many generic global PluginRuntime diagnostics;
# these must not evict both positive works from the 10-row memory budget.
# Fixture rows here are synthetic, NEVER a playback certification.
def papadustream_positive(fixture: str, state: str) -> dict:
    item = row("papadustream", fixture, 48256460354)
    item.update(
        requestType="movie",
        nativeExtractionZeroObserved=False,
        nativeExtractionPositiveObserved=True,
        nativeExtractionReturnedCount=1,
        quickJsReturned=1,
        quickJsPhases=["call", "result"],
        playerStates=[state],
        playerFailureClasses=["short_media"] if state == "short_media" else [],
        nativeProofDebtTasks=[{
            "kind": "missing_media_identity_or_transport_proof",
            "blockedStage": "conflicting_evidence" if state == "ready"
                             else "node_native_stream_hash_unmatched",
            "nextEvidenceTool": "identity_provenance_reconciliation" if state == "ready"
                                else "node_native_final_media_receipt",
        }],
    )
    return item

deadpool = papadustream_positive("deadpool-2016", "short_media")
ready_conflict = papadustream_positive("health-movie-157336", "ready")
generic_rows = []
for i in range(17):
    item = row("papadustream", f"generic-zero-{i}", 48256460354)
    item.update(
        nativeRuntimeUnattributedPhases=["fetch_status"],
        nativeRuntimeUnattributedCategories=["none"],
        nativeRuntimeUnattributedHttpClasses=["2xx", "4xx"],
        nativeRuntimeResponseHintPairs=[{
            "httpClass": "2xx",
            "resourceKindHint": ["player_path_hint", "episode_script", "search_path_hint"][i % 3],
            "responseShapeHint": [
                "html_prefix", "json_object_prefix", "hls_prefix",
                "empty_body", "javascript_prefix", "unknown",
            ][i % 6],
        }],
        quickJsPhases=["call", "result"],
    )
    generic_rows.append(item)
older_error = row("papadustream", "old-dns-witness", 48239923147, family="fetch")
crowded = mod.retain_native_history_families([
    *generic_rows, deadpool, ready_conflict, older_error,
])
assert len(crowded) == 10, crowded
assert deadpool in crowded, "one short native stream must survive generic zero-family overflow"
assert ready_conflict in crowded, "READY with identity conflict is positive extraction, NOT certified playback"
assert older_error in crowded, "native error family cannot be hidden by generic 2xx/4xx"
assert all(x.get("proofAuthority") is False
           and x.get("publicationAuthority") is False
           and x.get("providerMutationAuthority") is False
           for x in crowded)
assert sum(x.get("nativeExtractionPositiveObserved") is True for x in crowded) == 2
assert all(x.get("nativeRunId") != str(48256460354) or
           x.get("provider") == "papadustream" for x in crowded)

print("FIELD_NATIVE_HISTORY_SOURCE_POSITIVES_RETAINED "
      "real_run_reproduced=48256460354 provider=papadustream "
      "positive_short_media=true positive_ready_conflicting_identity=true "
      "distinct_transport_error_preserved=true capped=10 "
      "identity_certified=false provider_repairs=0")
