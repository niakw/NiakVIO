#!/usr/bin/env python3
"""Select only canonical declared lanes for a source-pinned native provider corpus.

Transport aliases (e.g. anime implemented via tv) are not separate semantic
works. This selection is scheduling-only: no provider is credited with playback
or identity proof, and an absent compatible lane fails closed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

from rotating_corpus import fixture_by_slug, canonical_lane, all_fixtures


def select(manifest: dict[str, Any], provider: str, fixture_slugs: list[str]) -> list[str]:
    wanted = str(provider or "").strip().casefold().replace("_", "-")
    active = [
        row for row in manifest.get("scrapers") or []
        if isinstance(row, dict)
        and str(row.get("id") or "").strip().casefold().replace("_", "-") == wanted
        and row.get("enabled") is True
    ]
    if len(active) != 1:
        raise ValueError("native target requires exactly one enabled manifest provider")
    row=active[0]
    types=row.get("canonicalSupportedTypes")
    if not isinstance(types,list) or not types:
        types=row.get("supportedTypes") or []
    declared={
        str(kind).strip().casefold()
        for kind in types if str(kind).strip().casefold() in {"movie","tv","anime"}
    }
    selected: list[str] = []
    observed_lanes: set[str] = set()
    for slug in fixture_slugs:
        fixture=fixture_by_slug(str(slug))
        lane=canonical_lane(fixture)
        if lane not in declared or lane in observed_lanes:
            continue
        observed_lanes.add(lane)
        selected.append(str(slug))
    if not selected:
        raise ValueError("native target has no semantically compatible corpus fixture")
    return selected


def replay_positive_retest_fixtures(
    manifest: dict[str, Any],
    provider: str,
    manifest_path: Path,
    report: dict[str, Any],
    evidence: dict[str, Any],
    *,
    root: Path | None = None,
    historical_scheduling_only: bool = False,
) -> list[str]:
    """Prioritize Retest works for native diagnosis, never proof or publication.

    Report/evidence are independent observations from the same Retest. Historical
    test rows without current JS digest parity must not influence native scheduling.
    Every selected slug is resolved from the canonical shared fixture registry.
    """
    wanted = str(provider or "").strip().casefold().replace("_", "-")
    active = [
        row for row in manifest.get("scrapers") or []
        if isinstance(row, dict)
        and str(row.get("id") or "").strip().casefold().replace("_", "-") == wanted
        and row.get("enabled") is True
    ]
    if len(active) != 1:
        raise ValueError("native Retest handoff requires exactly one enabled provider")
    raw_types = active[0].get("canonicalSupportedTypes")
    if not isinstance(raw_types, list) or not raw_types:
        raw_types = active[0].get("supportedTypes") or []
    declared = {str(x).strip().casefold() for x in raw_types
                if str(x).strip().casefold() in {"movie", "tv", "anime"}}
    # Anchor the owned provider asset to the exact selected manifest tree,
    # including France/no-anime projection paths. This also permits an
    # isolated synthetic checkout in the no-network contract tests.
    if root is None:
        root = manifest_path.resolve().parent
        if root.name in {"vf", "no-anime", "vf-no-anime"}:
            root = root.parent
    root = Path(root).resolve()
    relative = str(active[0].get("filename") or "")
    owned = (manifest_path.resolve().parent / relative).resolve()
    try:
        owned.relative_to(root / "providers")
    except ValueError:
        return []
    if not owned.is_file():
        return []
    actual_sha = hashlib.sha256(owned.read_bytes()).hexdigest()
    if not re.fullmatch(r"[0-9a-f]{64}", actual_sha):
        return []
    if not (
        evidence.get("proofAuthority") is False
        and evidence.get("publicationAuthority") is False
        and re.fullmatch(r"[0-9a-f]{40}", str(evidence.get("sourceNiakvioSha") or ""))
        and re.fullmatch(r"[0-9]+-retest", str(evidence.get("sourceCensusRunId") or ""))
        and report.get("resolved_scope") == "explicit"
        and wanted in [
            str(x).strip().casefold().replace("_", "-")
            for x in report.get("selected_providers") or []
        ]
    ):
        return []

    evidence_rows = [x for x in evidence.get("rows") or [] if isinstance(x, dict)]
    approved = {
        "playable_verified", "playable_unverified"
    }
    matched: list[tuple[int, str, str]] = []
    for row in report.get("rows") or []:
        if not isinstance(row, dict):
            continue
        if str(row.get("provider_id") or "").strip().casefold().replace("_", "-") != wanted:
            continue
        if str(row.get("status") or "") not in approved:
            continue
        if row.get("identity_safe") is not True:
            continue
        if int(row.get("contradictions") or 0) != 0:
            continue
        playable = int(row.get("playable") or 0)
        if playable <= 0:
            continue
        original = row.get("fixture")
        if not isinstance(original, dict):
            continue
        slug = str(original.get("slug") or "")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,95}", slug):
            continue
        try:
            canonical = fixture_by_slug(slug)
            lane = canonical_lane(canonical)
        except (KeyError, ValueError):
            continue
        if lane not in declared:
            continue
        if any(
            str(original.get(key) or 0) != str(canonical.get(key) or 0)
            for key in ("tmdbId", "season", "episode")
        ) or canonical_lane(original) != lane:
            continue

        source_rows = [
            x for x in evidence_rows
            if str(x.get("provider") or "").strip().casefold().replace("_", "-") == wanted
            and str(x.get("lane") or "") == lane
            and (
                bool(re.fullmatch(r"[a-f0-9]{64}", str(x.get("providerArtifactSha256") or "")))
                and str(x.get("providerArtifactSha256")) != "0" * 64
                and (
                    str(x.get("providerArtifactSha256")).lower() != actual_sha
                    if historical_scheduling_only else
                    str(x.get("providerArtifactSha256")).lower() == actual_sha
                )
            )
            and str(x.get("status") or "") == str(row.get("status") or "")
            and int(x.get("playable") or 0) > 0
            and int(x.get("verified") or 0) >= 0
            and x.get("proofAuthority") is False
            and x.get("publicationAuthority") is False
            and x.get("nativePlaybackAuthority") is False
            and isinstance(x.get("fixture"), dict)
            and all(
                str(x["fixture"].get(key) or 0) == str(canonical.get(key) or 0)
                for key in ("tmdbId", "season", "episode")
            )
        ]
        if len(source_rows) != 1:
            continue
        matched.append((playable, lane, slug))

    # Order by strongest current independent media observation first, one per
    # semantic lane. This is a fixture choice, never source identity authority.
    selected: list[str] = []
    seen_lanes: set[str] = set()
    for _playable, lane, slug in sorted(matched, key=lambda x: (-x[0], x[1], x[2])):
        if lane not in seen_lanes:
            seen_lanes.add(lane)
            selected.append(slug)
    return selected



def replay_archived_positive_fixtures(
    manifest: dict[str, Any],
    provider: str,
    manifest_path: Path,
    history: dict[str, Any],
    *,
    root: Path | None = None,
) -> list[str]:
    """Recover archived positive *works* when they vanished from latest Retest.

    Previous provider bytes are never executable candidates or current proof.
    A canonical fixture can be scheduled only after a strict history schema,
    provider ownership, exact old source provenance and unambiguous TMDB/S/E
    mapping. Deliberately do not use arbitrary media URLs or archived titles.
    """
    if not isinstance(history, dict) or not (
        history.get("schemaVersion") == 1
        and history.get("authority") == "historical-exact-bundle-diagnostics-only"
        and history.get("proofAuthority") is False
        and history.get("publicationAuthority") is False
    ):
        return []
    wanted = str(provider or "").strip().casefold().replace("_", "-")
    active = [
        row for row in manifest.get("scrapers") or []
        if isinstance(row, dict)
        and str(row.get("id") or "").strip().casefold().replace("_", "-") == wanted
        and row.get("enabled") is True
    ]
    if len(active) != 1:
        return []
    types = active[0].get("canonicalSupportedTypes") or active[0].get("supportedTypes") or []
    declared = {str(kind).strip().casefold() for kind in types
                if str(kind).strip().casefold() in {"movie", "tv", "anime"}}
    base = manifest_path.resolve().parent
    if root is None:
        root = base.parent if base.name in {"vf", "no-anime", "vf-no-anime"} else base
    root = Path(root).resolve()
    owned = (base / str(active[0].get("filename") or "")).resolve()
    try:
        owned.relative_to(root / "providers")
    except ValueError:
        return []
    if not owned.is_file():
        return []
    # Only match independent canonical registry identities; archived evidence
    # never supplies title text, year, release or media classification.
    registry: dict[tuple[str, str, int, int], list[str]] = {}
    for canonical in all_fixtures():
        slug = str(canonical.get("slug") or "")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,95}", slug):
            continue
        lane = canonical_lane(canonical)
        if lane not in declared:
            continue
        key = (lane, str(canonical.get("tmdbId") or ""),
               int(canonical.get("season") or 0),
               int(canonical.get("episode") or 0))
        registry.setdefault(key, []).append(slug)
    rejected_reasons = {
        "wrong_season_episode", "wrong_episode", "strong_title_mismatch",
        "forbidden_title_alias", "media_filename_title_mismatch",
        "fixture_duration_mismatch", "provider_tmdb_route_mismatch",
        "provider_source_coordinate_mismatch", "provider_source_title_mismatch",
    }
    winners: dict[str, tuple[int, str]] = {}
    for item in history.get("rows") or []:
        if not isinstance(item, dict):
            continue
        if str(item.get("provider") or "").strip().casefold().replace("_", "-") != wanted:
            continue
        lane = str(item.get("lane") or "").strip().casefold()
        fixture = item.get("fixture")
        if lane not in declared or not isinstance(fixture, dict):
            continue
        if (item.get("proofAuthority") is not False
                or item.get("publicationAuthority") is not False
                or item.get("nativePlaybackAuthority") is not False
                or str(item.get("status") or "") not in {"playable_unverified", "playable_verified"}
                or type(item.get("playable")) is not int
                or not 1 <= item["playable"] <= 40
                or type(item.get("raw")) is not int
                or not item["playable"] <= item["raw"] <= 10000
                or type(item.get("verified")) is not int
                or not 0 <= item["verified"] <= item["playable"]
                or not re.fullmatch(r"[a-f0-9]{64}", str(item.get("providerArtifactSha256") or ""))
                or str(item.get("providerArtifactSha256")) == "0" * 64
                or not re.fullmatch(r"[a-f0-9]{40}", str(item.get("sourceNiakvioSha") or ""))
                or not re.fullmatch(r"[0-9]+-retest", str(item.get("sourceCensusRunId") or ""))):
            continue
        reasons = item.get("identityReasons")
        if not isinstance(reasons, list) or any(
            not isinstance(reason, str) or reason in rejected_reasons
            for reason in reasons
        ):
            continue
        if type(fixture.get("season")) is not int or type(fixture.get("episode")) is not int:
            continue
        tmdb = str(fixture.get("tmdbId") or "")
        if not re.fullmatch(r"[0-9]{1,9}", tmdb):
            continue
        key = (lane, tmdb, fixture["season"], fixture["episode"])
        candidates = registry.get(key, [])
        if len(candidates) != 1:
            continue
        slug = candidates[0]
        ranked = (-item["playable"], slug)
        if lane not in winners or ranked < winners[lane]:
            winners[lane] = ranked
    return [winners[lane][1] for lane in sorted(winners)]



def select_with_retest(
    manifest: dict[str, Any],
    provider: str,
    baseline_fixtures: list[str],
    manifest_path: Path,
    retest_report: dict[str, Any],
    retest_evidence: dict[str, Any],
    *,
    root: Path | None = None,
    retest_history: dict[str, Any] | None = None,
) -> tuple[list[str], list[str]]:
    """Exact Retest, previous-work diagnostic, then independent rotating."""
    baseline = select(manifest, provider, baseline_fixtures)
    positives = replay_positive_retest_fixtures(
        manifest, provider, manifest_path, retest_report, retest_evidence,
        root=root,
    )
    # A previous exact provider asset may have been regenerated without the
    # source-positive work changing. Its proof is stale, but the canonical
    # fixture itself is useful to isolate native/client regressions.
    # Only use a stale fixture if no exact-current positive exists in its lane.
    exact_lanes = {canonical_lane(fixture_by_slug(slug)) for slug in positives}
    historical = [
        slug for slug in replay_positive_retest_fixtures(
            manifest, provider, manifest_path, retest_report, retest_evidence,
            root=root, historical_scheduling_only=True,
        )
        if canonical_lane(fixture_by_slug(slug)) not in exact_lanes
    ]
    history_candidates = replay_archived_positive_fixtures(
        manifest, provider, manifest_path, retest_history or {}, root=root
    )
    already = {canonical_lane(fixture_by_slug(slug)) for slug in [*positives, *historical]}
    history_only = [
        slug for slug in history_candidates
        if canonical_lane(fixture_by_slug(slug)) not in already
    ]
    # Mandatory independent rotating baseline is never removed. Neither a
    # stale fixture nor archived Retest grants identity/decoded proof.
    observed: set[str] = set()
    output: list[str] = []
    for slug in [*positives, *historical, *history_only, *baseline]:
        if slug not in observed:
            observed.add(slug)
            output.append(slug)
    return output, positives


def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--provider",required=True)
    p.add_argument("--fixture",action="append",default=[],required=True)
    p.add_argument("--retest-results", type=Path)
    p.add_argument("--retest-evidence", type=Path)
    p.add_argument("--retest-history", type=Path)
    args=p.parse_args()
    manifest=json.loads(args.manifest.read_text(encoding="utf-8"))
    if bool(args.retest_results) != bool(args.retest_evidence):
        raise SystemExit("native Retest fixture handoff requires report and evidence together")
    if args.retest_results:
        try:
            report=json.loads(args.retest_results.read_text(encoding="utf-8"))
            evidence=json.loads(args.retest_evidence.read_text(encoding="utf-8"))
            history = (
                json.loads(args.retest_history.read_text(encoding="utf-8"))
                if args.retest_history and args.retest_history.is_file() else {}
            )
            fixtures, positives=select_with_retest(
                manifest, args.provider, args.fixture, args.manifest,
                report, evidence, retest_history=history,
            )
            archived = [
                slug for slug in replay_archived_positive_fixtures(
                    manifest,args.provider,args.manifest,history
                )
                if slug in fixtures and slug not in positives
            ]
            historical=[
                slug for slug in replay_positive_retest_fixtures(
                    manifest,args.provider,args.manifest,report,evidence,
                    historical_scheduling_only=True,
                )
                if slug in fixtures and slug not in positives
            ]
        except (FileNotFoundError, json.JSONDecodeError):
            fixtures, positives, historical, archived=select(manifest,args.provider,args.fixture), [], [], []
        print(
            "FIELD_NATIVE_RETEST_FIXTURE_HANDOFF provider="+args.provider
            +" comparable_positives="+str(len(positives))
            +" historical_fixture_candidates="+str(len(historical))
            +" archived_positive_works="+str(len([x for x in archived if x not in historical]))
            +" independent_baseline="+str(len(fixtures)-len(set([*positives,*historical,*archived])))
            +" historical_proof_reused=false"
            +" proof_authority=false publication=false",
            file=sys.stderr,
        )
    else:
        fixtures=select(manifest,args.provider,args.fixture)
    for slug in fixtures:
        print(slug)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
