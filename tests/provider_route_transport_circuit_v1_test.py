#!/usr/bin/env python3
"""Isolated fail-closed regression: 5xx must not consume a full repair wave."""
from __future__ import annotations

import collections
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import recover_provider_routes_from_upstreams as recovery  # noqa: E402

FIXTURES = {
    "movie": [{"slug": "movie-a"}, {"slug": "movie-b"}, {"slug": "movie-c"}],
    "tv": [{"slug": "tv-a"}],
}
ALL = ["movie-a", "movie-b", "movie-c", "tv-a"]


def scenario(signatures: dict[str, str], positive: set[str] = frozenset(),
             success: set[str] = frozenset()) -> tuple[dict, dict]:
    calls = collections.Counter()

    def worker(_path, fixture, *, upstream, timeout):
        slug = fixture["slug"]
        calls[slug] += 1
        return {
            "status": "ok",
            "streams": 1 if slug in positive else 0,
            "rawStreams": 0,
            "network": [],
            "serverSuccess": slug in success,
            "transient": signatures.get(slug, ""),
            "fetched": slug in success,
        }

    with (
        patch.object(recovery, "source_for_provider", return_value=(Path("source.js"), {"kind": "mock"})),
        patch.object(recovery, "semantic_types", return_value=["movie", "tv"]),
        patch.object(recovery, "FIXTURES", FIXTURES),
        patch.object(recovery, "run_worker", side_effect=worker),
        patch.object(recovery, "_worker_retry_reason", side_effect=lambda r: r["transient"] if not r["streams"] else ""),
        patch.object(recovery, "_worker_success_fetch_count", side_effect=lambda r: int(r["fetched"])),
        patch.object(recovery, "derive_task_routes", return_value=[]),
    ):
        result = recovery.recover_one(
            "source-test", {"entry": {}}, None, {}, {}, Path("/tmp"), timeout=1, attempts=3
        )
    return result, calls


result, calls = scenario({slug: "http-502" for slug in ALL})
assert result["status"] == "transport-blocked", result
assert result["transportCircuit"] == {
    "reason": "http-502", "scope": "provider", "publicationAllowed": False
}
assert calls == {"movie-a": 3, "movie-b": 3}, calls
assert len(result["tasks"]) == 2 and result["routeData"] == []

# A previously positive stream or independently successful HTTP fetch must
# keep exploration running; no circuit can erase observed source evidence.
for positive, successful in [({"movie-a"}, set()), (set(), {"movie-a"})]:
    result, calls = scenario(
        {"movie-b": "http-502", "movie-c": "http-502", "tv-a": "http-502"},
        positive=positive, success=successful,
    )
    assert result["transportCircuit"] is None
    assert set(calls) == set(ALL), calls

# Different 5xx or rate limiting (429) is not evidence of one repeated
# transport failure; never hide fixtures or misclassify the source.
result, calls = scenario({
    "movie-a": "http-500", "movie-b": "http-502",
    "movie-c": "http-503", "tv-a": "http-429",
})
assert result["transportCircuit"] is None and set(calls) == set(ALL), calls

result, calls = scenario({slug: "http-429" for slug in ALL})
assert result["transportCircuit"] is None and set(calls) == set(ALL), calls

result, calls = scenario({"movie-a": "http-502"})
assert result["transportCircuit"] is None and set(calls) == set(ALL), calls
print("provider route transport circuit: repeated 5xx isolated, prior positives preserved")
