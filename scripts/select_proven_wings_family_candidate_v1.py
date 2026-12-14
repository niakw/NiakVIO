#!/usr/bin/env python3
"""Candidate-only family Lego selection from exact proof-bearing upstream routes.

A historical *positive* source route is a strategy prior, not a native playback
certificate. Candidate execution is isolated in the Fast Repair workspace;
nothing here edits committed provider DATA or enables a production provider.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SEED_ROUTE = re.compile(r"^/seed\?mediaId=\{(?:id|tmdbId)\}$", re.I)
PIN = re.compile(r"^[0-9a-f]{64}$", re.I)
FAMILY_IMPORT = "from provider_wings_runtime_common import render_wings_runtime"


def canonical(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def host(value: object) -> str:
    try:
        parsed = urlsplit(str(value or "").strip())
        return (parsed.hostname or "").casefold().rstrip(".") if parsed.scheme == "https" else ""
    except ValueError:
        return ""


def adapter_for(provider: str, api_host: str, official_site: str) -> str:
    """Discover checked-in first-party Wings Lego by convention, not a site patch."""
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,80}", provider):
        return ""
    relative = f"scripts/provider_patches/{provider.replace('-', '_')}_runtime_v1.py"
    path = ROOT / relative
    if not path.is_file():
        return ""
    code = path.read_text(encoding="utf-8")
    if FAMILY_IMPORT not in code or f'"providerId":"{provider}"' not in code:
        return ""
    # Match the existing authored adapter to exact observed family API and
    # official origin. Never infer a new executable endpoint from a vague host.
    api = re.search(r'cfg\.get\("api_base"\)\s+or\s+"(https://[^"]+)"', code)
    origin = re.search(r'cfg\.get\("origin"\)\s+or\s+"(https://[^"]+)"', code)
    if not api or not origin or host(api.group(1)) != api_host:
        return ""
    if not host(official_site) or host(official_site) != host(origin.group(1)):
        return ""
    return relative


def proven_wings_adapter(record: dict[str, Any], provider: str, official_site: str) -> tuple[str, dict[str, Any]]:
    """Require independent movie+TV source proofs; do not promote by host alone."""
    origin_lanes: dict[str, set[str]] = defaultdict(set)
    origins: dict[str, set[str]] = defaultdict(set)
    for row in record.get("routeData") or []:
        if not isinstance(row, dict):
            continue
        lane = canonical(row.get("semanticType"))
        url_host = host(row.get("origin"))
        source = row.get("source") if isinstance(row.get("source"), dict) else {}
        if (
            lane not in {"movie", "tv"}
            or not url_host
            or not SEED_ROUTE.fullmatch(str(row.get("route") or ""))
            or str(row.get("role") or "").casefold() not in {"detail", "api"}
            or str(row.get("method") or "").upper() != "GET"
            or row.get("requestSpecReusable") is not True
            or row.get("providerValueCorrelation") is not True
            or int(row.get("proofModelVersion") or 0) < 5
            or int(row.get("status") or 0) != 200
            or int(row.get("taskStreamCount") or 0) < 1
            or int(row.get("taskRawStreamCount") or 0) < 1
            or str(source.get("kind") or "") != "upstream"
            or not PIN.fullmatch(str(source.get("sha256") or ""))
        ):
            continue
        fingerprint = str(source["sha256"])
        origins[url_host].add(fingerprint)
        origin_lanes[url_host].add(lane)
    for api_host, lanes in sorted(origin_lanes.items()):
        if lanes != {"movie", "tv"} or len(origins[api_host]) != 1:
            continue
        adapter = adapter_for(provider, api_host, official_site)
        if adapter:
            return adapter, {
                "family": "wings-v1",
                "apiHost": api_host,
                "proofLanes": sorted(lanes),
                "sourcePinned": True,
                "nativePlaybackCertified": False,
            }
    return "", {}


def apply_candidate(
    overrides: dict[str, Any], merged: dict[str, Any], targets: set[str]
) -> tuple[bool, list[dict[str, Any]]]:
    patches = overrides.get("provider_patches")
    if not isinstance(patches, dict):
        raise ValueError("provider_patches missing")
    observations = {
        canonical(row.get("providerId")): row
        for row in merged.get("providers") or []
        if isinstance(row, dict) and canonical(row.get("providerId"))
    }
    selected: list[dict[str, Any]] = []
    changed = False
    for provider in sorted(targets):
        patch = patches.get(provider)
        observation = observations.get(provider)
        if not isinstance(patch, dict) or not isinstance(observation, dict):
            continue
        adapter, evidence = proven_wings_adapter(observation, provider, str(patch.get("official_site") or ""))
        if not adapter:
            continue
        # A first-party authoring Lego is executable DATA only for this candidate.
        # Avoid rewriting current identity semantics when an explicit owned
        # identity contract already exists.
        scripts = [str(x) for x in patch.get("provider_lego_scripts") or [] if str(x).strip()]
        if adapter not in scripts:
            scripts.append(adapter)
            patch["provider_lego_scripts"] = scripts
            changed = True
        desired_identity = {
            "mode": "external_id",
            "requires_tmdb_before_run": True,
            "required_fields": ["tmdbId", "mediaType", "title", "year"],
        }
        if not isinstance(patch.get("identity_input"), dict):
            patch["identity_input"] = desired_identity
            changed = True
        selected.append({"provider": provider, "lego": adapter, **evidence})
    return changed, selected


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--recovery", type=Path, required=True)
    parser.add_argument("--overrides", type=Path, default=Path("provider-overrides.json"))
    parser.add_argument("--output", type=Path, default=Path("automation/provider-wings-candidate-selection.json"))
    parser.add_argument("--provider", action="append", required=True)
    args = parser.parse_args()
    def absolute(path: Path) -> Path:
        return path if path.is_absolute() else ROOT / path
    recovery_path = absolute(args.recovery)
    output_path = absolute(args.output)
    overrides_path = absolute(args.overrides)
    merged = json.loads(recovery_path.read_text(encoding="utf-8"))
    overrides = json.loads(overrides_path.read_text(encoding="utf-8"))
    changed, selected = apply_candidate(overrides, merged, {canonical(x) for x in args.provider})
    if changed:
        overrides_path.write_text(json.dumps(overrides, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = {
        "schemaVersion": 1,
        "mode": "workspace-candidate-only",
        "sourceReport": str(args.recovery),
        "selectedCount": len(selected),
        "selected": selected,
        "productionAuthority": False,
        "nativePlaybackAuthority": False,
        "publishedFilesChanged": False,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("FIELD_PROVEN_WINGS_CANDIDATE "
          f"selected={len(selected)} providers={','.join(x['provider'] for x in selected)} "
          "source=source-pinned-route-data-v5 native_playback=false publication=false",
          flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
