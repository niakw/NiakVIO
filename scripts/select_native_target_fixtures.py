#!/usr/bin/env python3
"""Select only canonical declared lanes for a source-pinned native provider corpus.

Transport aliases (e.g. anime implemented via tv) are not separate semantic
works. This selection is scheduling-only: no provider is credited with playback
or identity proof, and an absent compatible lane fails closed.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from rotating_corpus import fixture_by_slug, canonical_lane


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


def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--provider",required=True)
    p.add_argument("--fixture",action="append",default=[],required=True)
    args=p.parse_args()
    manifest=json.loads(args.manifest.read_text(encoding="utf-8"))
    for slug in select(manifest,args.provider,args.fixture):
        print(slug)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
