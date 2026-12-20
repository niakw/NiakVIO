#!/usr/bin/env python3
"""Build sanitized current-execution evidence for Brain from disabled-recovery health.

The payload is diagnostic only: it never grants proof, mutation or publication
authority. It reuses the same public evidence projectors as the hosted Brain
repair loop so no raw provider URL, token, header value or response body is
copied into the Brain prompt.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import capture_brain_live_context as capture  # noqa: E402
import evaluate_brain_llm_force_candidates as verifier  # noqa: E402
from address_reference_evidence import address_scope, public_address_fields  # noqa: E402
from http_response_evidence import (  # noqa: E402
    public_http_observation,
    public_network_error_code,
    public_reader_probe,
)
from observed_media_evidence import public_observed_media_probe  # noqa: E402

PROVIDER_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
EPISODIC = {"tv", "anime"}


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def fixture_category(fixture: dict[str, Any]) -> str:
    return str(fixture.get("category") or fixture.get("mediaType") or "").strip().casefold()


def fixture_key(fixture: dict[str, Any]) -> tuple[Any, ...] | None:
    category = fixture_category(fixture)
    tmdb = str(fixture.get("tmdbId") or "").strip()
    if not category or not tmdb.isdigit():
        return None
    season = fixture.get("season") if category in EPISODIC else None
    episode = fixture.get("episode") if category in EPISODIC else None
    return (
        category,
        tmdb,
        season if type(season) is int else None,
        episode if type(episode) is int else None,
    )


def first_fixture_key(rows: Any, fallback_category: str) -> tuple[Any, ...] | None:
    if not isinstance(rows, list):
        return None
    for row in rows:
        if not isinstance(row, dict):
            continue
        normalized = {
            **row,
            "category": row.get("category") or row.get("mediaType") or fallback_category,
        }
        key = fixture_key(normalized)
        if key is not None:
            return key
    return None


def expected_fixture_keys(
    required_categories: list[str],
    reference: dict[str, Any],
    *,
    anime: bool = False,
) -> dict[str, set[tuple[Any, ...]]]:
    """Mirror health_check candidateProfile() primary fixture selection per lane.

    Anime-focused catalogues use config.fixtures.anime_movie as their movie
    lane. Accept either movie source when the profile reports anime support so
    a valid primary fixture is not misread as incomplete.
    """
    expected: dict[str, set[tuple[Any, ...]]] = {}
    for category in required_categories:
        accepted: set[tuple[Any, ...]] = set()
        if category == "movie":
            movie_key = first_fixture_key(reference.get("movie"), "movie")
            if movie_key is not None:
                accepted.add(movie_key)
            if anime:
                anime_movie_key = first_fixture_key(reference.get("anime_movie"), "movie")
                if anime_movie_key is not None:
                    accepted.add(anime_movie_key)
        elif category in {"tv", "anime"}:
            key = first_fixture_key(reference.get(category), category)
            if key is not None:
                accepted.add(key)
        if accepted:
            expected[category] = accepted
    return expected


def network_evidence(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    payload = [{
        **public_address_fields(event),
        "fixture": event.get("fixture_label"),
        "stage": event.get("stage"),
        "host": event.get("host"),
        "status": event.get("status"),
        "functions": event.get("provider_function_names", [])[:8],
        "error_code": public_network_error_code(event.get("error_code")),
        "response_structure": event.get("response_structure"),
        "media_observation": event.get("media_observation"),
        "http_observation": public_http_observation(event.get("http_observation")),
        "reader_user_agent_probe": public_reader_probe(event.get("reader_user_agent_probe")) or None,
        "observed_media_probe": public_observed_media_probe(event.get("observed_media_probe"))
        if public_address_fields(event) else None,
        "announced_players": int(event.get("declared_player_candidate_count") or 0),
    } for event in events[:12]]
    omitted_scopes = {address_scope(event.get("address_scope")) for event in events[12:]}
    for event in payload:
        if event.get("address_scope") in omitted_scopes:
            event["address_trace_truncated"] = True
    return payload


def build(provider: str, stage: Path, health_path: Path) -> dict[str, Any]:
    if not PROVIDER_ID.fullmatch(provider):
        raise ValueError("invalid provider")
    source_sha = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], text=True, cwd=ROOT
    ).strip()
    if not re.fullmatch(r"[0-9a-f]{40}", source_sha):
        raise ValueError("invalid source SHA")
    health = load(health_path)
    result = verifier.provider_result(health, provider)
    owned_names = capture.provider_owned_function_names(stage, provider)
    events, names = capture.prioritized_execution(result, owned_names)
    fixture_rows = verifier.fixture_summary(result)
    profile = result.get("candidate_profile") if isinstance(result.get("candidate_profile"), dict) else {}
    required_raw = profile.get("required_fixture_categories")
    required = [
        str(value or "").strip().casefold()
        for value in (required_raw if isinstance(required_raw, list) else [])
        if str(value or "").strip()
    ]
    reference = load(ROOT / "health-config.json").get("fixtures") or {}
    expected = expected_fixture_keys(
        required,
        reference if isinstance(reference, dict) else {},
        anime=profile.get("anime") is True,
    )
    actual = {
        key for test in result.get("tests") or [] if isinstance(test, dict)
        for fixture in [test.get("fixture") if isinstance(test.get("fixture"), dict) else {}]
        if (key := fixture_key(fixture)) is not None
    }
    fixture_selection_complete = bool(expected) and all(
        bool(accepted & actual) for accepted in expected.values()
    )
    return {
        "provider": provider,
        "sourceSha": source_sha,
        "preflight_status": str(result.get("status") or "").strip().casefold()[:48],
        "preflight_playable": verifier.runtime_repair.playable_stream_count(result),
        "preflight_identity_contradictions": verifier.runtime_repair.identity_contradiction_count(result),
        "active_functions": names[:6],
        "fixture_evidence": fixture_rows,
        "expected_fixture_count": len(expected),
        "fixture_selection_complete": fixture_selection_complete,
        "network_evidence": network_evidence(events),
        "publicationAuthority": False,
        "proofAuthority": False,
        "mutationAuthority": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", required=True)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--health", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    provider = str(args.provider).strip().casefold()
    payload = build(provider, args.stage, args.health)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        "FIELD_DISABLED_RECOVERY_LIVE_CONTEXT",
        f"provider={provider}",
        f"fixture_selection_complete={str(payload['fixture_selection_complete']).lower()}",
        f"network_events={len(payload['network_evidence'])}",
        f"active_functions={len(payload['active_functions'])}",
        "publication=false",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
