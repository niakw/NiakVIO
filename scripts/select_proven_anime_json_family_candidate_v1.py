#!/usr/bin/env python3
"""Candidate-only anime JSON catalogue Lego from independent, source-pinned routes.

Historical upstream-positive media is a causal prior, never production playback
authority. This selector runs after source recovery and before one-provider
materialization in the isolated Fast Repair checkout; it does not edit manifests.
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
PIN = re.compile(r"[a-f0-9]{64}", re.I)
PROVIDER = re.compile(r"[a-z0-9][a-z0-9-]{0,80}")
FAMILY = "catalogue-json-anime-seasons-v1"
MODE = "catalogue_json_seasons_v1"


def canon(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def public_root(value: object) -> str:
    """Exact HTTPS public origin, no embedded auth, path/query or private IP."""
    try:
        parsed = urlsplit(str(value or "").strip())
        host = (parsed.hostname or "").lower().rstrip(".")
        if (
            parsed.scheme != "https" or not host or parsed.username or parsed.password
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment
            or host in {"localhost", "0.0.0.0"}
            or host.endswith((".localhost", ".local", ".internal"))
        ):
            return ""
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            if not ip.is_global:
                return ""
        return "https://" + host + (f":{parsed.port}" if parsed.port else "")
    except ValueError:
        return ""


def authored_adapter(provider: str) -> str:
    if not PROVIDER.fullmatch(provider):
        return ""
    relative = f"scripts/provider_patches/{provider.replace('-', '_')}_runtime_v1.py"
    path = ROOT / relative
    shared = ROOT / "scripts/provider_patches/anime_catalogue_runtime_common.py"
    if not path.is_file() or not shared.is_file():
        return ""
    source = path.read_text(encoding="utf-8")
    dispatcher = shared.read_text(encoding="utf-8")
    if (
        "from catalogue_json_anime_runtime_common import CATALOGUE_JSON_SEASONS_JS" not in source
        or "CATALOGUE_JSON_SEASONS_JS" not in source
        or 'c.mode==="catalogue_json_seasons_v1"' not in dispatcher
    ):
        return ""
    return relative


def proven_json_catalogue(
    record: dict[str, Any], provider: str
) -> tuple[str, str, dict[str, Any]]:
    """Match both live source routes on one fixture/host/exact upstream blob."""
    evidence: dict[tuple[str, str, str, str], set[str]] = defaultdict(set)
    for row in record.get("routeData") or []:
        if not isinstance(row, dict):
            continue
        route = str(row.get("route") or "")
        if route not in {"/fr/data/search.json", "/anime/{slug}"}:
            continue
        src = row.get("source") if isinstance(row.get("source"), dict) else {}
        origin = public_root(row.get("origin"))
        source_uri = str(src.get("url") or src.get("providerUrl") or "")
        fixture = str(row.get("fixture") or "").strip()
        digest = str(src.get("sha256") or "")
        source_id = str(src.get("sourceId") or "").strip()
        if (
            not origin or not PIN.fullmatch(digest)
            or not source_id or not fixture or len(fixture) > 160
            or not source_uri.endswith(f"/providers/{provider}.js")
            or src.get("kind") not in {"upstream", "upstream-current"}
            or canon(row.get("semanticType")) != "anime"
            or str(row.get("role") or "").lower() not in {"detail", "api"}
            or str(row.get("method") or "").upper() != "GET"
            or row.get("requestSpecReusable") is not True
            or int(row.get("proofModelVersion") or 0) < 5
            or int(row.get("status") or 0) != 200
            or int(row.get("taskStreamCount") or 0) < 1
            or int(row.get("taskRawStreamCount") or 0) < 1
            or (route == "/anime/{slug}" and row.get("providerValueCorrelation") is not True)
        ):
            continue
        evidence[(origin, digest, source_id, fixture)].add(route)
    for (origin, digest, source_id, fixture), routes in sorted(evidence.items()):
        if routes != {"/fr/data/search.json", "/anime/{slug}"}:
            continue
        adapter = authored_adapter(provider)
        if adapter:
            return adapter, origin, {
                "family": FAMILY,
                "sourcePinned": True,
                "sourceId": source_id,
                "sourceSha256": digest,
                "sourceFixture": fixture,
                "proofRoutes": sorted(routes),
                "nativePlaybackCertified": False,
            }
    return "", "", {}


def reusable_lkg_json_pair(registry: dict[str, Any], provider: str) -> dict[str, Any] | None:
    """Return one exact-source paired route prior, never an acceptance verdict.

    Persisted LKG is allowed to *seed* a fresh isolated candidate when the
    current recovery wave only explored another family (e.g. legacy WordPress).
    A current JSON-route negative must instead win over the older prior.
    """
    if not isinstance(registry, dict):
        return None
    providers = registry.get("providers")
    entry = providers.get(provider) if isinstance(providers, dict) else None
    if not isinstance(entry, dict):
        return None
    source = entry.get("source")
    if not isinstance(source, dict):
        return None
    if (
        source.get("kind") not in {"upstream", "upstream-current"}
        or not PIN.fullmatch(str(source.get("sha256") or ""))
        or not str(source.get("url") or "").endswith(f"/providers/{provider}.js")
        or not str(source.get("sourceId") or "").strip()
    ):
        return None
    rows = [
        item for item in entry.get("routeData") or []
        if isinstance(item, dict)
        and item.get("route") in {"/fr/data/search.json", "/anime/{slug}"}
    ]
    if len(rows) != 2 or {row["route"] for row in rows} != {
        "/fr/data/search.json", "/anime/{slug}"
    }:
        return None
    for row in rows:
        pinned = row.get("source")
        if not isinstance(pinned, dict) or any(
            pinned.get(key) != source.get(key)
            for key in ("kind", "sourceId", "sha256", "url")
        ):
            return None
    return {"routeData": rows}


def apply_candidate(
    overrides: dict[str, Any], merged: dict[str, Any], targets: set[str],
    lkg: dict[str, Any] | None = None,
) -> tuple[bool, list[dict[str, Any]]]:
    patches = overrides.get("provider_patches")
    if not isinstance(patches, dict):
        raise ValueError("provider_patches missing")
    observations = {
        canon(row.get("providerId")): row
        for row in merged.get("providers") or []
        if isinstance(row, dict) and canon(row.get("providerId"))
    }
    selected = []
    changed = False
    for provider in sorted(targets):
        patch, observation = patches.get(provider), observations.get(provider)
        if not isinstance(patch, dict):
            continue
        if not isinstance(observation, dict):
            observation = {}
        adapter, base, provenance = proven_json_catalogue(observation, provider)
        if not adapter and isinstance(lkg, dict):
            # A current observation of these exact JSON paths (even a failed
            # one) supersedes stored LKG. Other-family routes do not.
            current_json = [
                row for row in observation.get("routeData") or []
                if isinstance(row, dict)
                and row.get("route") in {"/fr/data/search.json", "/anime/{slug}"}
            ]
            if not current_json:
                prior = reusable_lkg_json_pair(lkg, provider)
                if prior:
                    adapter, base, provenance = proven_json_catalogue(prior, provider)
                    if adapter:
                        provenance.update({
                            "sourceEvidence": "persisted-exact-source-route-proof-lkg",
                            "freshPlaybackEvidence": False,
                            "liveRevalidationRequired": True,
                            "candidateOnlyPrior": True,
                        })
        if not adapter:
            continue
        # The existing authored provider Lego remains the only runnable code.
        scripts = [str(x) for x in patch.get("provider_lego_scripts") or [] if str(x).strip()]
        if adapter not in scripts:
            scripts.append(adapter)
            patch["provider_lego_scripts"] = scripts
            changed = True
        options = patch.get("provider_lego_options")
        if not isinstance(options, dict):
            options = {}
            patch["provider_lego_options"] = options
            changed = True
        current = options.get(adapter)
        if not isinstance(current, dict):
            current = {}
        next_options = dict(current)
        next_options["mode"] = MODE
        next_options["base"] = base
        next_options["provider"] = provider
        if next_options != current:
            options[adapter] = next_options
            changed = True
        selected.append({"provider": provider, "lego": adapter, "baseHost": urlsplit(base).hostname, **provenance})
    return changed, selected


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--recovery", type=Path, required=True)
    parser.add_argument("--lkg", type=Path, default=Path("automation/provider-route-proof-lkg.json"))
    parser.add_argument("--overrides", type=Path, default=Path("provider-overrides.json"))
    parser.add_argument("--output", type=Path, default=Path("automation/provider-anime-json-candidate-selection.json"))
    parser.add_argument("--provider", action="append", required=True)
    args = parser.parse_args()
    def absolute(path: Path) -> Path:
        return path if path.is_absolute() else ROOT / path
    merged = json.loads(absolute(args.recovery).read_text(encoding="utf-8"))
    override_path = absolute(args.overrides)
    overrides = json.loads(override_path.read_text(encoding="utf-8"))
    registry_path = absolute(args.lkg)
    registry = json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.is_file() else {}
    changed, selected = apply_candidate(
        overrides, merged, {canon(x) for x in args.provider}, lkg=registry
    )
    if changed:
        override_path.write_text(json.dumps(overrides, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = {
        "schemaVersion": 1,
        "mode": "isolated-candidate-only",
        "sourceReport": str(args.recovery),
        "selectedCount": len(selected),
        "selected": selected,
        "productionAuthority": False,
        "nativePlaybackAuthority": False,
        "publishedFilesChanged": False,
    }
    out = absolute(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("FIELD_PROVEN_ANIME_JSON_CANDIDATE "
          f"selected={len(selected)} providers={','.join(x['provider'] for x in selected)} "
          "source=source-pinned-paired-route-v5 native_playback=false publication=false",
          flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
