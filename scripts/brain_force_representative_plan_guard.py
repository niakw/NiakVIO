#!/usr/bin/env python3
"""Fail closed when a requested representative FORCE never selects its profile.

This proves plan selection only, NOT provider mutation or media playback.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any


MANIFEST_PATHS = (
    "manifest.json",
    "vf/manifest.json",
    "no-anime/manifest.json",
    "vf-no-anime/manifest.json",
)


def _provider_id(value: Any) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def current_provider_path(root: Path, provider: str) -> Path:
    """Resolve the one current provider file projected by production manifests."""
    provider = _provider_id(provider)
    candidates: set[Path] = set()
    for relative in MANIFEST_PATHS:
        manifest = (root / relative).resolve()
        if not manifest.is_file():
            raise ValueError(f"missing production manifest: {relative}")
        try:
            document = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"invalid production manifest: {relative}") from exc
        rows = document.get("scrapers")
        if not isinstance(rows, list):
            raise ValueError(f"invalid scrapers list in production manifest: {relative}")
        for row in rows:
            if not isinstance(row, dict) or _provider_id(row.get("id")) != provider:
                continue
            filename = str(row.get("filename") or "").strip()
            if not filename:
                raise ValueError(f"current provider missing filename in {relative}: {provider}")
            target = (manifest.parent / filename).resolve()
            try:
                target.relative_to(root.resolve())
            except ValueError as exc:
                raise ValueError(f"provider path escapes repository: {filename}") from exc
            candidates.add(target)
    if not candidates:
        raise ValueError(f"representative absent from production manifests: {provider}")
    if len(candidates) != 1:
        names = ",".join(sorted(str(path.relative_to(root.resolve())) for path in candidates))
        raise ValueError(f"production manifests disagree on provider bytes: {provider}: {names}")
    target = next(iter(candidates))
    if not target.is_file():
        raise ValueError(f"current provider file missing: {target.relative_to(root.resolve())}")
    return target


def current_provider_sha256(root: Path, provider: str) -> str:
    return hashlib.sha256(current_provider_path(root, provider).read_bytes()).hexdigest()


def executed_parent_sha256(report: dict[str, Any], *, provider: str, profile: str) -> str:
    """Return the unique generated-parent digest for the exact FORCE experiment."""
    provider = _provider_id(provider)
    profile = str(profile or "").strip().casefold()
    found: set[str] = set()
    for wave in report.get("waves") or []:
        if not isinstance(wave, dict):
            continue
        for batch in wave.get("batches") or []:
            if not isinstance(batch, dict):
                continue
            brain = batch.get("brain") or {}
            for row in brain.get("attemptDiagnostics") or []:
                if not isinstance(row, dict):
                    continue
                if _provider_id(row.get("provider")) != provider:
                    continue
                if str(row.get("profile") or "").strip().casefold() != profile:
                    continue
                if str(row.get("status") or "").strip().casefold() != "generated":
                    continue
                digest = str(row.get("parentSha256") or "").strip().casefold()
                if re.fullmatch(r"[a-f0-9]{64}", digest):
                    found.add(digest)
    if len(found) != 1:
        raise ValueError(
            f"exact FORCE generated parent is not unique: provider={provider} "
            f"profile={profile} parents={len(found)}"
        )
    return next(iter(found))


def verify_current_parent(
    report: dict[str, Any], *, provider: str, profile: str, root: Path,
) -> str:
    expected = current_provider_sha256(root, provider)
    observed = executed_parent_sha256(report, provider=provider, profile=profile)
    if observed != expected:
        raise ValueError(
            "representative FORCE tested superseded provider bytes: "
            f"provider={_provider_id(provider)} observed={observed[:16]} "
            f"current={expected[:16]}"
        )
    return observed


def verify(report: dict[str, Any], *, provider: str, profile: str, run_id: str = "", source_sha: str = "") -> int:
    provider = provider.strip().casefold().replace("_", "-")
    profile = profile.strip().casefold()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", provider):
        raise ValueError("invalid representative provider")
    if not re.fullmatch(r"[a-z][a-z0-9_]*_v[0-9]+", profile):
        raise ValueError("invalid preferred FORCE strategy")
    if report.get("schemaVersion") != 1:
        raise ValueError("invalid Brain report schema")
    # A persistent "latest" report from an older FORCE against the same
    # provider/profile is not evidence of this run. Bind provenance to the
    # workflow's own immutable run id and source commit when provided.
    if run_id:
        if not re.fullmatch(r"[0-9]{8,20}", run_id):
            raise ValueError("invalid GitHub FORCE run identifier")
        expected = run_id + "-pre-repair"
        if report.get("sourceCensusRunId") != expected or (
            (report.get("experienceMemory") or {}).get("sourceRunId") != expected
        ):
            raise ValueError("stale Brain report: source run does not match requested FORCE")
    if source_sha:
        if not re.fullmatch(r"[a-f0-9]{40}", source_sha):
            raise ValueError("invalid FORCE source SHA")
        if (report.get("experienceMemory") or {}).get("sourceSha") != source_sha:
            raise ValueError("stale Brain report: tested source SHA differs")
    processed = [
        str(value).strip().casefold().replace("_", "-")
        for value in report.get("processedProviders") or []
    ]
    if processed != [provider]:
        raise ValueError("report is not the exact isolated representative")
    matched = 0
    examined = 0
    for wave in report.get("waves") or []:
        if not isinstance(wave, dict):
            continue
        for batch in wave.get("batches") or []:
            if not isinstance(batch, dict):
                continue
            plans = (batch.get("brain") or {}).get("plans") or {}
            if not isinstance(plans, dict):
                continue
            for plan in plans.values():
                if not isinstance(plan, dict):
                    continue
                if str(plan.get("providerId") or "").casefold().replace("_", "-") != provider:
                    continue
                examined += 1
                if (
                    plan.get("forcePreferredSelected") is True
                    and plan.get("postExhaustionStrategyProfile") == profile
                    and plan.get("allowedProfiles") == [profile]
                    and plan.get("action") == "probe-targeted-repair"
                ):
                    matched += 1
    if not matched:
        raise ValueError(
            f"requested FORCE strategy not selected for {provider}: "
            f"profile={profile} examined={examined}"
        )
    return matched


def verify_batch(report: dict[str, Any], *, providers: list[str], profile: str, run_id: str = "", source_sha: str = "") -> int:
    clean = [value.strip().casefold().replace("_", "-") for value in providers]
    if not clean or len(clean) != len(set(clean)):
        raise ValueError("invalid batch providers")
    for provider in clean:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", provider):
            raise ValueError("invalid representative provider")
    profile = profile.strip().casefold()
    if not re.fullmatch(r"[a-z][a-z0-9_]*_v[0-9]+", profile):
        raise ValueError("invalid preferred FORCE strategy")
    if report.get("schemaVersion") != 1:
        raise ValueError("invalid Brain report schema")
    if run_id:
        if not re.fullmatch(r"[0-9]{8,20}", run_id):
            raise ValueError("invalid GitHub FORCE run identifier")
        expected = run_id + "-pre-repair"
        if report.get("sourceCensusRunId") != expected or (
            (report.get("experienceMemory") or {}).get("sourceRunId") != expected
        ):
            raise ValueError("stale Brain report: source run does not match requested FORCE")
    if source_sha:
        if not re.fullmatch(r"[a-f0-9]{40}", source_sha):
            raise ValueError("invalid FORCE source SHA")
        if (report.get("experienceMemory") or {}).get("sourceSha") != source_sha:
            raise ValueError("stale Brain report: tested source SHA differs")
    processed = [
        str(value).strip().casefold().replace("_", "-")
        for value in report.get("processedProviders") or []
    ]
    if len(processed) != len(clean) or set(processed) != set(clean):
        raise ValueError("report is not the exact requested provider batch")
    total = 0
    for provider in clean:
        matched = 0
        for wave in report.get("waves") or []:
            if not isinstance(wave, dict):
                continue
            for batch in wave.get("batches") or []:
                if not isinstance(batch, dict):
                    continue
                plans = (batch.get("brain") or {}).get("plans") or {}
                if not isinstance(plans, dict):
                    continue
                for plan in plans.values():
                    if not isinstance(plan, dict):
                        continue
                    if str(plan.get("providerId") or "").casefold().replace("_", "-") != provider:
                        continue
                    if (
                        plan.get("forcePreferredSelected") is True
                        and plan.get("postExhaustionStrategyProfile") == profile
                        and plan.get("allowedProfiles") == [profile]
                        and plan.get("action") == "probe-targeted-repair"
                    ):
                        matched += 1
        if not matched:
            raise ValueError(f"requested FORCE strategy not selected for {provider}: profile={profile}")
        total += matched
    return total


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--provider", default="")
    parser.add_argument("--providers", default="")
    parser.add_argument("--profile", required=True)
    parser.add_argument("--run-id", default="")
    parser.add_argument("--source-sha", default="")
    parser.add_argument("--require-current-parent", action="store_true")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        batch_providers = [value.strip() for value in args.providers.split(",") if value.strip()]
        if batch_providers:
            matched = verify_batch(
                report, providers=batch_providers, profile=args.profile,
                run_id=args.run_id, source_sha=args.source_sha,
            )
            parents = []
            if args.require_current_parent:
                for provider in batch_providers:
                    parents.append(verify_current_parent(
                        report, provider=provider, profile=args.profile,
                        root=args.root.resolve(),
                    ))
            suffix = f" current_parent_sha256={','.join(parents)}" if parents else ""
            print(f"FIELD_BRAIN_FORCE_REPRESENTATIVE_SELECTION verified=true matched_plans={matched}"
                  f" batch_providers={len(batch_providers)}{suffix} terminal_media_proof=false publication_authority=false")
            return 0
        if not args.provider:
            raise ValueError("provider or providers required")
        matched = verify(report, provider=args.provider, profile=args.profile, run_id=args.run_id, source_sha=args.source_sha)
        parent = ""
        if args.require_current_parent:
            parent = verify_current_parent(
                report, provider=args.provider, profile=args.profile, root=args.root.resolve(),
            )
    except (OSError, UnicodeError, ValueError, TypeError):
        print("FIELD_BRAIN_FORCE_REPRESENTATIVE_SELECTION verified=false")
        return 2
    suffix = f" current_parent_sha256={parent}" if parent else ""
    print(f"FIELD_BRAIN_FORCE_REPRESENTATIVE_SELECTION verified=true matched_plans={matched}"
          f"{suffix} terminal_media_proof=false publication_authority=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
