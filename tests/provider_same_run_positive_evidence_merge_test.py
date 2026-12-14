#!/usr/bin/env python3
from pathlib import Path
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "same_run_merge",
    ROOT / "scripts" / "merge_provider_same_run_positive_evidence.py",
)
assert SPEC and SPEC.loader
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)

base = {
    "rows": [
        {
            "provider_id": "alpha",
            "semantic_type": "movie",
            "status": "no_streams",
            "debug_stage": "provider_network_zero_result",
            "raw": 0,
            "playable": 0,
            "verified": 0,
            "contradictions": 0,
            "samples": [{"fixture_title": "Old", "fixture": {"tmdbId": "1", "mediaType": "movie"}}],
        },
        {
            "provider_id": "beta",
            "semantic_type": "movie",
            "status": "playable_verified",
            "debug_stage": "provider_returned_streams",
            "raw": 3,
            "playable": 2,
            "verified": 2,
            "contradictions": 0,
        },
        {
            "provider_id": "gamma",
            "semantic_type": "tv",
            "status": "wrong_content",
            "debug_stage": "provider_returned_streams",
            "raw": 1,
            "playable": 1,
            "verified": 0,
            "contradictions": 1,
        },
    ]
}
supplement = {
    "rows": [
        {
            "provider_id": "alpha",
            "semantic_type": "movie",
            "status": "playable_verified",
            "debug_stage": "provider_returned_streams",
            "raw": 2,
            "playable": 2,
            "verified": 2,
            "contradictions": 0,
            "samples": [{"fixture_title": "Proof", "fixture": {"tmdbId": "2", "mediaType": "movie"}}],
        },
        {
            "provider_id": "beta",
            "semantic_type": "movie",
            "status": "no_streams",
            "debug_stage": "provider_network_zero_result",
            "raw": 0,
            "playable": 0,
            "verified": 0,
            "contradictions": 0,
        },
        {
            "provider_id": "gamma",
            "semantic_type": "tv",
            "status": "wrong_content",
            "debug_stage": "provider_returned_streams",
            "raw": 4,
            "playable": 4,
            "verified": 4,
            "contradictions": 1,
        },
        {
            "provider_id": "delta",
            "semantic_type": "anime",
            "status": "candidate_ok",
            "debug_stage": "provider_returned_streams",
            "raw": 1,
            "playable": 0,
            "verified": 0,
            "contradictions": 0,
        },
    ]
}

merged, applied = mod.merge(base, supplement)
by_key = {(r["provider_id"], r["semantic_type"]): r for r in merged["rows"]}

assert by_key[("alpha", "movie")]["verified"] == 2
assert {s["fixture_title"] for s in by_key[("alpha", "movie")]["samples"]} == {"Old", "Proof"}
assert by_key[("beta", "movie")]["verified"] == 2
assert by_key[("gamma", "tv")]["contradictions"] == 1
assert by_key[("gamma", "tv")]["verified"] == 0
assert by_key[("delta", "anime")]["raw"] == 1

assert merged["verified_providers"] == ["alpha", "beta"]
assert merged["playable_providers"] == ["alpha", "beta", "gamma"]
assert merged["raw_providers"] == ["alpha", "beta", "delta", "gamma"]
assert merged["accepted_playable_providers"] == ["alpha", "beta"]
assert merged["wrong_content_providers"] == ["gamma"]
assert {row["provider"] for row in applied} == {"alpha", "delta"}


# Across distinct provider families, explicit identity rejection and same-fixture
# contradictions cannot be erased by a numerically stronger quick positive.
conflict_base = {"rows": [
    {"provider_id": "epsilon", "semantic_type": "tv", "status": "wrong_content",
     "raw": 1, "playable": 1, "verified": 0, "contradictions": 1,
     "samples": [{"fixture": {"tmdbId": "10", "mediaType": "tv", "season": 1, "episode": 1},
                  "fixture_title": "Same episode", "status": "wrong_content"}]},
    {"provider_id": "zeta", "semantic_type": "anime", "status": "no_streams",
     "raw": 0, "playable": 0, "verified": 0, "contradictions": 0},
]}
conflict_supplement = {"rows": [
    {"provider_id": "epsilon", "semantic_type": "tv", "status": "playable_verified",
     "raw": 2, "playable": 2, "verified": 2, "contradictions": 0, "identity_safe": True,
     "samples": [{"fixture": {"tmdbId": "10", "mediaType": "tv", "season": 1, "episode": 1},
                  "fixture_title": "Same episode", "status": "playable_verified"}]},
    {"provider_id": "zeta", "semantic_type": "anime", "status": "playable_verified",
     "raw": 2, "playable": 2, "verified": 2, "contradictions": 0, "identity_safe": False},
]}
conflict_merged, conflict_applied = mod.merge(conflict_base, conflict_supplement)
conflict_rows = {row["provider_id"]: row for row in conflict_merged["rows"]}
assert conflict_applied == []
assert conflict_rows["epsilon"]["status"] == "wrong_content"
assert conflict_rows["epsilon"]["contradictions"] == 1
assert len(conflict_rows["epsilon"]["samples"]) == 2
assert conflict_merged["same_run_positive_evidence_merge"]["conflictCount"] == 2
assert conflict_merged["accepted_playable_providers"] == []
assert conflict_merged["verified_providers"] == []
assert conflict_merged["wrong_content_providers"] == ["epsilon", "zeta"]
assert conflict_merged["playable_providers"] == ["epsilon"]



# Reject a supplemental wrong-work observation even when the earlier same-run
# base row was verified. Distinct anime/movie/TV lanes must never borrow
# identity authority from each other's stream counters.
reverse_base = {"rows": [
    {"provider_id": "movie-proof", "semantic_type": "movie",
     "status": "playable_verified", "raw": 2, "playable": 2,
     "verified": 2, "contradictions": 0,
     "samples": [{"fixture_title": "Movie A", "status": "playable_verified"}]},
    {"provider_id": "anime-proof", "semantic_type": "anime",
     "status": "no_streams", "raw": 0, "playable": 0, "verified": 0,
     "contradictions": 0, "identity_safe": False},
    {"provider_id": "tv-proof", "semantic_type": "tv",
     "status": "playable_unverified", "raw": 1, "playable": 1,
     "verified": 0, "contradictions": 0},
]}
reverse_supplement = {"rows": [
    {"provider_id": "movie-proof", "semantic_type": "movie",
     "status": "wrong_content", "raw": 0, "playable": 0,
     "verified": 0, "contradictions": 1,
     "samples": [{"fixture_title": "Movie B", "status": "wrong_content"}]},
    {"provider_id": "anime-proof", "semantic_type": "anime",
     "status": "playable_verified", "raw": 3, "playable": 3,
     "verified": 3, "contradictions": 0, "identity_safe": True},
    {"provider_id": "tv-proof", "semantic_type": "tv",
     "status": "no_streams", "raw": 0, "playable": 0,
     "verified": 0, "contradictions": 0, "identity_safe": False},
]}
reverse_merged, reverse_applied = mod.merge(reverse_base, reverse_supplement)
reverse = {r["provider_id"]: r for r in reverse_merged["rows"]}
assert reverse_applied == []
assert reverse["movie-proof"]["status"] == "wrong_content"
assert reverse["movie-proof"]["identity_safe"] is False
assert reverse["movie-proof"]["contradictions"] == 1
assert len(reverse["movie-proof"]["samples"]) == 2
assert reverse["anime-proof"]["identity_safe"] is False
assert reverse["anime-proof"]["verified"] == 0
assert reverse["tv-proof"]["identity_safe"] is False
assert reverse_merged["verified_providers"] == []
assert reverse_merged["accepted_playable_providers"] == []
assert reverse_merged["same_run_positive_evidence_merge"]["conflictCount"] == 3
assert reverse_merged["wrong_content_providers"] == [
    "anime-proof", "movie-proof", "tv-proof"
]

print("same-run positive evidence monotonic and identity-conflict merge test passed")
