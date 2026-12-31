#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import provider_priority_order as order  # noqa: E402

POLICY = {
    "score_weights": {
        "catalogue_coverage": 50,
        "mean_stream_score": 20,
        "cross_platform_consistency": 5,
        "transport_success": 5,
        "response_time": 15,
        "vf_value": 3,
        "specialist_value": 2,
    },
    "eligibility": {"slow_execution_ms": 30000},
    "response_time": {"fast_ms": 4000, "slow_ms": 12000, "slow_providers_last": True},
}


def provider(pid: str, *, general: bool = True, vf: bool = False, types: list[str] | None = None) -> dict:
    return {
        "canonicalId": pid,
        "scraper": {
            "id": pid.upper(),
            "enabled": True,
            "supportedTypes": types or ["movie", "tv"],
        },
        "projections": {"general": general, "vf": vf},
    }


def portfolio_row(pid: str, *, coverage: float, mean_score: float, duration: int = 2000) -> dict:
    return {
        "provider": pid,
        "opportunities": 6,
        "catalogueCoverageRate": coverage,
        "meanStreamScore": mean_score,
        "streamRowCount": 6,
        "crossPlatformFixtures": 6,
        "crossPlatformFixtureRate": 1.0,
        "transportSuccessRate": 1.0,
        "averageDurationMs": duration,
    }


assert sum(int(value) for value in POLICY["score_weights"].values()) == 100


catalog = {
    "providers": [
        provider("alpha"),
        provider("beta"),
        provider("gamma", general=False, vf=True, types=["anime"]),
    ],
    "manifestOrder": {"general": ["alpha", "beta"], "vf": ["gamma"]},
}
status = {"providers": [{"provider": "alpha", "status": "FULL OK"}, {"provider": "beta", "status": "FULL OK"}]}
portfolio = {
    "providers": [
        portfolio_row("alpha", coverage=1.0, mean_score=70),
        portfolio_row("beta", coverage=0.67, mean_score=100),
        portfolio_row("gamma", coverage=1.0, mean_score=90),
    ]
}
ranked, by_id = order.score_providers(catalog, portfolio, status, None, POLICY)
assert by_id["alpha"]["priorityScore"] > by_id["beta"]["priorityScore"], by_id
assert by_id["gamma"]["priorityScore"] > by_id["alpha"]["priorityScore"], by_id
assert by_id["alpha"]["crossPlatformConsistency"] == 1.0, by_id["alpha"]
assert by_id["alpha"]["priorityScore"] <= 100, by_id["alpha"]
assert by_id["alpha"]["meanStreamScore"] == 70.0, by_id["alpha"]
assert by_id["alpha"]["meanStreamScoreSource"] == "native_tv", by_id["alpha"]
assert by_id["alpha"]["meanStreamScoreProvisional"] is False, by_id["alpha"]
assert by_id["alpha"]["meanStreamScoreFallbackValue"] is None, by_id["alpha"]
general_order = order.order_projection(["beta", "alpha"], by_id)
assert general_order == ["alpha", "beta"], general_order

# Mean stream score breaks ties at equal coverage.
tie = {
    "providers": [
        portfolio_row("low", coverage=0.67, mean_score=40),
        portfolio_row("high", coverage=0.67, mean_score=95),
    ]
}
tie_catalog = {"providers": [provider("low"), provider("high")]}
_, tie_ranked = order.score_providers(tie_catalog, tie, status, None, POLICY)
assert order.order_projection(["low", "high"], tie_ranked) == ["high", "low"], tie_ranked

# Census sample evidence ranks a provider absent from the native TV run.
census = {
    "rows": [
        {
            "provider_id": "zeta",
            "samples": [
                {"streams_returned": 1, "duration_ms": 1500},
                {"streams_returned": 1, "duration_ms": 2000},
                {"streams_returned": 0, "duration_ms": 9000},
            ],
        },
        {
            "provider_id": "dead",
            "samples": [{"streams_returned": 0, "duration_ms": 9000}],
        },
        {
            "provider_id": "mixed",
            "semantic_type": "movie",
            "samples": [{"streams_returned": 1, "duration_ms": 1500}],
        },
        {
            "provider_id": "mixed",
            "semantic_type": "tv",
            "samples": [{"streams_returned": 0, "duration_ms": 5000}],
        },
    ]
}
fallback_catalog = {
    "providers": [
        provider("zeta", general=False, vf=True),
        provider("dead", general=False, vf=True),
        provider("mixed", general=False, vf=True),
    ]
}
_, fallback = order.score_providers(fallback_catalog, None, status, census, POLICY)
assert fallback["zeta"]["coverageRate"] == round(2 / 3, 4), fallback["zeta"]
assert fallback["zeta"]["meanStreamScore"] is None, fallback["zeta"]
assert fallback["zeta"]["meanStreamScoreSource"] == "provisional_fallback", fallback["zeta"]
assert fallback["zeta"]["meanStreamScoreProvisional"] is True, fallback["zeta"]
assert fallback["zeta"]["meanStreamScoreFallbackValue"] == 35.0, fallback["zeta"]
assert fallback["zeta"]["crossPlatformConsistency"] == 1.0, fallback["zeta"]
assert fallback["mixed"]["crossPlatformConsistency"] == 0.5, fallback["mixed"]
assert fallback["mixed"]["meanStreamScore"] is None, fallback["mixed"]
assert fallback["mixed"]["meanStreamScoreSource"] == "provisional_fallback", fallback["mixed"]
assert fallback["dead"]["meanStreamScore"] is None, fallback["dead"]
assert fallback["dead"]["meanStreamScoreSource"] == "unavailable", fallback["dead"]
assert fallback["dead"]["meanStreamScoreProvisional"] is False, fallback["dead"]
assert fallback["dead"]["meanStreamScoreFallbackValue"] is None, fallback["dead"]
assert fallback["zeta"]["priorityScore"] > fallback["dead"]["priorityScore"], fallback
assert by_id["alpha"]["crossPlatformConsistency"] == 1.0, by_id["alpha"]

# Disabled providers stay after enabled providers even with a higher score.
enabled_order = order.order_projection(["disabled", "enabled"], by_id, {"disabled": False, "enabled": True})
assert enabled_order == ["enabled", "disabled"], enabled_order

# Response time is an automatic criterion: a slow provider goes below a fast one
# even when coverage and stream quality are better, and the thresholds/weight
# come from policy so they can evolve like the other criteria.
slow_fast_ranked, slow_fast_by_id = order.score_providers(
    {"providers": [provider("fast"), provider("slow")]},
    {
        "providers": [
            portfolio_row("fast", coverage=1.0, mean_score=70, duration=6000),
            portfolio_row("slow", coverage=1.0, mean_score=95, duration=15000),
        ]
    },
    status,
    None,
    POLICY,
)
assert slow_fast_by_id["fast"]["responseTimeSlow"] is False, slow_fast_by_id["fast"]
assert slow_fast_by_id["slow"]["responseTimeSlow"] is True, slow_fast_by_id["slow"]
assert slow_fast_by_id["fast"]["responseTimeRate"] > slow_fast_by_id["slow"]["responseTimeRate"]
assert order.order_projection(["slow", "fast"], slow_fast_by_id) == ["fast", "slow"], slow_fast_by_id
slow_fast_by_id["slow"]["priorityScore"] = 99.0
assert slow_fast_by_id["slow"]["responseTimeSlow"] is True
assert order.order_projection(["slow", "fast"], slow_fast_by_id) == ["fast", "slow"], slow_fast_by_id

# Raising the configurable threshold moves the same provider back into the normal band.
relaxed = {**POLICY, "response_time": {"fast_ms": 4000, "slow_ms": 20000, "slow_providers_last": True}}
_, relaxed_by_id = order.score_providers(
    {"providers": [provider("fast"), provider("slow")]},
    {
        "providers": [
            portfolio_row("fast", coverage=1.0, mean_score=50, duration=6000),
            portfolio_row("slow", coverage=1.0, mean_score=95, duration=15000),
        ]
    },
    status,
    None,
    relaxed,
)
assert relaxed_by_id["slow"]["responseTimeSlow"] is False, relaxed_by_id["slow"]
assert relaxed_by_id["slow"]["priorityScore"] > relaxed_by_id["fast"]["priorityScore"], relaxed_by_id

# Apply updates catalog order, manifests and no-anime projections consistently.
manifest = {
    "name": "Global",
    "version": "1.0.0",
    "scrapers": [
        {"id": "ALPHA", "filename": "providers/alpha.js"},
        {"id": "BETA", "filename": "providers/beta.js"},
    ],
}
vf_manifest = {
    "name": "VF",
    "version": "1.0.0",
    "scrapers": [{"id": "GAMMA", "filename": "providers/gamma.js"}],
}
updated_catalog, updated_manifest, updated_vf, no_anime, vf_no_anime = order.apply_order(
    catalog, manifest, vf_manifest, {"general": general_order, "vf": ["gamma"]}
)
assert updated_catalog["manifestOrder"] == {"general": ["alpha", "beta"], "vf": ["gamma"]}
assert [row["id"] for row in updated_manifest["scrapers"]] == ["ALPHA", "BETA"]
assert [row["id"] for row in updated_vf["scrapers"]] == ["GAMMA"]
assert updated_manifest["scrapers"] == manifest["scrapers"]
assert [row["id"] for row in vf_no_anime["scrapers"]] == ["GAMMA"]

# Real catalog invariants still hold when ranking is computed.
real_catalog = json.loads((ROOT / "provider_catalog.json").read_text(encoding="utf-8"))
real_ranked, real_by_id = order.score_providers(real_catalog, None, None, None, POLICY)
assert len(real_ranked) == 66, len(real_ranked)
real_general = [pid for pid, row in real_by_id.items() if row["projections"]["general"]]
real_vf = [pid for pid, row in real_by_id.items() if row["projections"]["vf"]]
assert len(real_general) == 44 and len(real_vf) == 22
assert set(order.order_projection(real_general, real_by_id)) == set(real_general)
assert set(order.order_projection(real_vf, real_by_id)) == set(real_vf)

print("provider priority order tests passed")
