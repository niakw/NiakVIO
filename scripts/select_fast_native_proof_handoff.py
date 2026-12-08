#!/usr/bin/env python3
"""Select at most one exact-source official TV proof for a no-mutation Fast result.

This is a read-only handoff selector. Node streams and healthy scores do not
grant identity, decoded-video, repair, publication or native-playback authority.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SHA40 = re.compile(r"[0-9a-f]{40}")
IDENT = re.compile(r"[a-z0-9][a-z0-9._-]{0,80}")
FIXTURE = re.compile(r"[a-z0-9][a-z0-9._-]{0,100}")


def cid(value: object) -> str:
    return str(value or "").strip().lower().replace("_", "-")


def inactive(reason: str, sha: str) -> dict[str, Any]:
    return {
        "schemaVersion": 1,
        "eligible": False,
        "reason": reason,
        "sourceNiakvioSha": sha,
        "repairAuthority": False,
        "publicationAuthority": False,
        "nativePlaybackAuthority": False,
    }


def select(
    summary: dict[str, Any],
    global_manifest: dict[str, Any],
    vf_manifest: dict[str, Any],
    fixtures: dict[str, Any],
    source_sha: str,
    *,
    root: Path,
) -> dict[str, Any]:
    sha = str(source_sha or "").strip().lower()
    if not SHA40.fullmatch(sha):
        raise ValueError("exact 40-hex source SHA required")
    if not all(isinstance(value, dict) for value in (summary, global_manifest, vf_manifest, fixtures)):
        raise ValueError("handoff requires validated JSON objects")
    selected = summary.get("selectedProviders")
    validation_only = summary.get("proofValidationOnlyProviders")
    if not isinstance(selected, list) or not isinstance(validation_only, list):
        return inactive("missing-explicit-fast-proof-classification", sha)
    selected_ids = sorted({cid(p) for p in selected if IDENT.fullmatch(cid(p))})
    proof_ids = sorted({cid(p) for p in validation_only if IDENT.fullmatch(cid(p))})
    if len(selected_ids) != 1 or proof_ids != selected_ids:
        return inactive("not-a-single-proof-only-representative", sha)
    funnel = summary.get("brainAttemptFunnel")
    if not isinstance(funnel, dict):
        return inactive("missing-mutation-execution-funnel", sha)
    # A generated/compiled or positively retested provider must follow the
    # candidate/current-byte replay path, never this unchanged-production lane.
    if any((funnel.get(key) != 0) for key in
           ("generatedAttemptCount", "compiledProgramCount", "validatedRepairCount")):
        return inactive("mutation-path-requires-separate-client-acceptance", sha)
    if summary.get("candidateProviders") or summary.get("validatedProviders"):
        return inactive("mutated-candidate-is-not-proof-only", sha)
    provider = selected_ids[0]
    rows: list[dict[str, Any]] = []
    for manifest, prefix in ((global_manifest, ""), (vf_manifest, "../")):
        for entry in manifest.get("scrapers") or []:
            if isinstance(entry, dict) and cid(entry.get("id")) == provider:
                item = dict(entry)
                raw = str(item.get("filename") or "")
                if not raw.startswith(prefix + "providers/"):
                    return inactive("provider-is-not-active-managed-code", sha)
                item["filename"] = raw[len(prefix):]
                rows.append(item)
    if not rows or any(row.get("enabled") is False for row in rows):
        return inactive("provider-not-active-in-current-projection", sha)
    if len({row.get("filename") for row in rows}) != 1:
        return inactive("global-vf-bundle-identity-mismatch", sha)
    asset = str(rows[0]["filename"])
    parts = asset.split("/")
    if len(parts) != 2 or parts[0] != "providers" or not parts[1].endswith(".js"):
        return inactive("managed-provider-path-invalid", sha)
    real_root = root.resolve()
    raw_target = real_root / asset
    if raw_target.is_symlink():
        return inactive("current-provider-bytes-not-present", sha)
    target = raw_target.resolve()
    if target.parent != (real_root / "providers") or not target.is_file():
        return inactive("current-provider-bytes-not-present", sha)

    types = rows[0].get("canonicalSupportedTypes") or rows[0].get("supportedTypes") or []
    declared = {cid(x) for x in types if cid(x) in {"movie", "tv", "anime"}}
    catalog = fixtures.get("fixtures")
    if not isinstance(catalog, list) or not declared:
        return inactive("no-typed-official-fixture-registry", sha)

    eligible: list[tuple[int, str]] = []
    for entry in catalog:
        if not isinstance(entry, dict) or not isinstance(entry.get("fixture"), dict):
            continue
        slug = str(entry.get("slug") or "")
        if not FIXTURE.fullmatch(slug):
            continue
        matched = {cid(x) for x in entry.get("providers") or []}
        if provider not in matched:
            continue
        fixture = entry["fixture"]
        media_type = cid(fixture.get("mediaType"))
        if media_type not in declared:
            continue
        if not str(fixture.get("tmdbId") or "").isdigit() or not str(fixture.get("title") or "").strip():
            continue
        if media_type in {"anime", "tv"}:
            try:
                season, episode = int(fixture["season"]), int(fixture["episode"])
            except (KeyError, ValueError, TypeError):
                continue
            if season < 0 or episode < 1:
                continue
        priority = 0 if media_type == "anime" else 1 if media_type == "tv" else 2
        eligible.append((priority, slug))
    if not eligible:
        return inactive("no-representative-official-fixture-for-declared-types", sha)
    _, slug = sorted(eligible)[0]
    return {
        "schemaVersion": 1,
        "eligible": True,
        "sourceNiakvioSha": sha,
        "provider": provider,
        "targetFixture": slug,
        "device": "tv",
        "candidateRematerialize": False,
        "repairAuthority": False,
        "publicationAuthority": False,
        "nativePlaybackAuthority": False,
        "proofRole": "source-pinned-unchanged-provider-native-reader-qualification",
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--summary", type=Path, default=ROOT / "automation/provider-fast-repair-summary.json")
    p.add_argument("--global-manifest", type=Path, default=ROOT / "manifest.json")
    p.add_argument("--vf-manifest", type=Path, default=ROOT / "vf/manifest.json")
    p.add_argument("--fixtures", type=Path, default=ROOT / ".github/triggers/nuvio-client-lab.json")
    p.add_argument("--source-sha", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    def load(path: Path) -> dict[str, Any]:
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ValueError("JSON object required")
        return value
    payload = select(load(args.summary), load(args.global_manifest), load(args.vf_manifest),
                     load(args.fixtures), args.source_sha, root=ROOT)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("FIELD_FAST_NATIVE_PROOF_SELECTION eligible="
          + str(payload["eligible"]).lower()
          + " reason=" + str(payload.get("reason") or "eligible")
          + " provider=" + str(payload.get("provider") or "none")
          + " proof_authority=false")


if __name__ == "__main__":
    main()
