#!/usr/bin/env python3
"""Read-only same-work Node witness schedule for the official native TV bench.

Scheduling never establishes title/episode identity or decoded playback.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from rotating_corpus import fixture_by_slug, canonical_lane


def positive_int(x):
    return type(x) is int and 1 <= x <= 40


def zero_int(x):
    return type(x) is int and x == 0


def witnesses(manifest, provider, manifest_path, ledger, root=None):
    if not isinstance(ledger, dict):
        return []
    if (type(ledger.get("schemaVersion")) is not int
            or ledger["schemaVersion"] != 1
            or ledger.get("authority") != "node-fixture-scheduling-only"
            or any(ledger.get(k) is not False for k in
                   ("proofAuthority", "publicationAuthority", "nativePlaybackAuthority"))
            or not re.fullmatch(r"[a-f0-9]{40}", str(ledger.get("sourceNiakvioSha") or ""))
            or not re.fullmatch(r"[0-9]+", str(ledger.get("sourceRunId") or ""))):
        return []
    want = str(provider or "").strip().casefold().replace("_", "-")
    active = [x for x in manifest.get("scrapers") or [] if isinstance(x, dict)
              and str(x.get("id") or "").strip().casefold().replace("_", "-") == want
              and x.get("enabled") is True]
    if len(active) != 1:
        return []
    row = active[0]
    types = row.get("canonicalSupportedTypes") or row.get("supportedTypes") or []
    declared = {str(t).casefold() for t in types if str(t).casefold() in {"movie", "tv", "anime"}}
    base = manifest_path.resolve().parent
    if root is None:
        root = base.parent if base.name in {"vf", "no-anime", "vf-no-anime"} else base
    root = Path(root).resolve()
    actual_path = (base / str(row.get("filename") or "")).resolve()
    try:
        actual_path.relative_to(root / "providers")
    except ValueError:
        return []
    if not actual_path.is_file():
        return []
    digest = hashlib.sha256(actual_path.read_bytes()).hexdigest()
    found = {}
    for w in ledger.get("witnesses") or []:
        if not isinstance(w, dict) or str(w.get("provider") or "").casefold().replace("_", "-") != want:
            continue
        if w.get("providerArtifactSha256") != digest:
            continue
        if (w.get("identityStatus") not in {"unknown", "match"}
                or not zero_int(w.get("identityContradictions"))
                or not zero_int(w.get("syntheticTmdbFallbackCount"))
                or w.get("selectedSettingsProfile") != "empty"
                or not positive_int(w.get("nodeEnrichedStreams"))
                or not positive_int(w.get("nodeMinimalStreams"))):
            continue
        slug = str(w.get("fixtureSlug") or "")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,95}", slug):
            continue
        try:
            canonical = fixture_by_slug(slug)
            lane = canonical_lane(canonical)
        except (KeyError, ValueError):
            continue
        if lane not in declared or w.get("lane") != lane:
            continue
        if any(str(w.get(field) or 0) != str(canonical.get(field) or 0)
               for field in ("tmdbId", "season", "episode")):
            continue
        ranking = (-w["nodeMinimalStreams"], slug)
        if lane not in found or ranking < found[lane][0]:
            found[lane] = (ranking, slug)
    return [found[lane][1] for lane in sorted(found)]


def schedule(manifest, provider, manifest_path, ledger, selected, rotating, root=None):
    positive = witnesses(manifest, provider, manifest_path, ledger, root=root)
    result = list(dict.fromkeys([*positive, *selected]))
    for slug in positive:
        lane = canonical_lane(fixture_by_slug(slug))
        if any(other != slug and canonical_lane(fixture_by_slug(other)) == lane for other in result):
            continue
        alternate = next((s for s in rotating if s != slug and s not in result
                          and canonical_lane(fixture_by_slug(s)) == lane), None)
        if alternate:
            result.append(alternate)
    return result, positive


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--provider", required=True)
    parser.add_argument("--selected", action="append", required=True)
    parser.add_argument("--rotating", action="append", required=True)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    try:
        ledger = json.loads(args.ledger.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        ledger = {}
    result, positive = schedule(manifest, args.provider, args.manifest, ledger,
                                args.selected, args.rotating)
    print("FIELD_NATIVE_NODE_WITNESS_HANDOFF provider="+args.provider
          +" exact_positive_fixtures="+str(len(positive))
          +" selected_fixtures="+str(len(result))
          +" authority=diagnostic_only", file=sys.stderr)
    for slug in result:
        print(slug)


if __name__ == "__main__":
    main()
