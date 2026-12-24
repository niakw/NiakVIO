#!/usr/bin/env python3
"""Build a read-only shadow checkout with a live-derived census view for Brain.

The pinned Brain-LLM treats every DISABLED census row as lifecycle_disabled and
abstains before looking at current evidence. For a disabled-provider recovery
run we keep the repository census untouched. We create a temporary checkout of
symlinks where only the target census row exposes the current live failure to
the Brain planner. The shadow directory is outside the repository and carries
no proof, mutation or publication authority.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

PROVIDER_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
SHA = re.compile(r"^[0-9a-f]{40}$")
STATIC_PROVIDER_FAILURES = {
    "route-proven-gap",
    "chain-terminal-gap",
    "candidate-replay-gap",
    "provider-transport-gap",
    "media-extraction-gap",
    "variant-coverage-gap",
    "content-identity-gap",
    "api-discovery-gap",
    "provider-backend-isolation",
    "typed-api-execution",
    "identity-mismatch",
}
PLAYER_STAGES = {"player", "source", "media"}
LOOKUP_STAGES = {"search", "catalogue", "content_lookup", "detail", "episode"}


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def canon(value: object) -> str:
    return "-".join(str(value or "").strip().casefold().replace("_", "-").split())


def health_row(health: Any, provider: str) -> dict[str, Any]:
    rows = health.get("providers") or health.get("results") or [] if isinstance(health, dict) else []
    for row in rows:
        if not isinstance(row, dict):
            continue
        key = canon(row.get("provider") or row.get("canonical_id") or row.get("upstream_id") or row.get("id"))
        if key == provider:
            return row
    raise ValueError(f"{provider}: health row is missing")


def brainstorm_failure_class(root: Path, provider: str) -> str:
    try:
        from niakvio_brain_llm.niakvio_adapter import request_from_checkout
    except Exception:
        return ""
    try:
        request = request_from_checkout(root, provider)
    except Exception:
        return ""
    value = canon(getattr(request, "failure_class", ""))
    return value.replace("-", "_") if value in STATIC_PROVIDER_FAILURES else ""


def live_failure_class(live: dict[str, Any]) -> str:
    fixtures = [row for row in live.get("fixture_evidence") or [] if isinstance(row, dict)]
    failed = {
        str(row.get("fixture") or "")
        for row in fixtures
        if row.get("status") != "healthy"
        and type(row.get("streamsPlayable")) is int
        and row.get("streamsPlayable") == 0
    }
    events = [
        row for row in live.get("network_evidence") or []
        if isinstance(row, dict)
        and (not failed or not row.get("fixture") or str(row.get("fixture")) in failed)
    ]
    transport = False
    stages: set[str] = set()
    for row in events:
        stages.add(canon(row.get("stage")))
        status = row.get("status")
        page_signal = canon((row.get("http_observation") or {}).get("page_signal"))
        if (
            row.get("error_code")
            or (type(status) is int and (status in {401, 403, 429} or status >= 500))
            or any(token in page_signal for token in ("challenge", "denied", "blocked"))
        ):
            transport = True
    if transport:
        return "provider_transport_gap"
    if stages & PLAYER_STAGES:
        return "chain_terminal_gap"
    if stages & LOOKUP_STAGES:
        return "route_proven_gap"
    return ""


def make_shadow_root(root: Path, output_root: Path, census: dict[str, Any], head_sha: str) -> None:
    root = root.resolve()
    output_root = output_root.resolve()
    if output_root == root or root in output_root.parents:
        raise ValueError("shadow checkout must be outside the repository")
    if output_root.exists():
        if not output_root.is_dir() or any(output_root.iterdir()):
            raise ValueError("shadow checkout output directory must be empty")
    else:
        output_root.mkdir(parents=True)
    for entry in root.iterdir():
        if entry.name in {"automation", ".git"}:
            continue
        (output_root / entry.name).symlink_to(entry)
    # A minimal git dir lets plan_batch_from_checkout.py verify the exact SHA
    # without exposing or mutating the real repository git metadata.
    git_dir = output_root / ".git"
    (git_dir / "refs" / "heads").mkdir(parents=True)
    (git_dir / "objects").mkdir()
    (git_dir / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (git_dir / "refs" / "heads" / "main").write_text(head_sha + "\n", encoding="utf-8")
    (git_dir / "config").write_text(
        "[core]\n\trepositoryformatversion = 0\n\tbare = false\n",
        encoding="utf-8",
    )
    automation = output_root / "automation"
    automation.mkdir()
    for entry in (root / "automation").iterdir():
        if entry.name == "provider-census-status.json":
            continue
        (automation / entry.name).symlink_to(entry)
    (automation / "provider-census-status.json").write_text(
        json.dumps(census, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def prepare(
    root: Path,
    provider: str,
    live_path: Path,
    health_path: Path,
    output_root: Path,
    *,
    use_brain_adapter: bool = False,
) -> dict[str, Any]:
    provider = str(provider or "").strip().casefold().replace("_", "-")
    if not PROVIDER_ID.fullmatch(provider):
        raise ValueError("invalid provider")
    root = root.resolve()
    live = load(live_path)
    if not isinstance(live, dict):
        raise ValueError("live evidence must be an object")
    if live.get("provider") != provider:
        raise ValueError("live evidence provider mismatch")
    source_sha = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], text=True, cwd=root
    ).strip()
    if not SHA.fullmatch(source_sha) or live.get("sourceSha") != source_sha:
        raise ValueError("live evidence source SHA mismatch")
    health = load(health_path)
    row = health_row(health, provider)
    evidence = row.get("evidence") if isinstance(row.get("evidence"), dict) else {}
    status = canon(row.get("status"))
    playable = evidence.get("streams_playable")
    if type(playable) is not int:
        playable = sum(
            int(test.get("streams_playable") or 0)
            for test in row.get("tests") or []
            if isinstance(test, dict) and type(test.get("streams_playable")) is int
        )
    verified_identity = evidence.get("identity_verified_streams")
    if type(verified_identity) is not int:
        verified_identity = sum(
            int(test.get("identity_verified_streams") or 0)
            for test in row.get("tests") or []
            if isinstance(test, dict) and type(test.get("identity_verified_streams")) is int
        )
    override = False
    failure_class = ""
    reason = "aggregate_healthy_requires_identity_replay"
    if live.get("fixture_selection_complete") is True:
        if status == "healthy" and playable > 0 and verified_identity == 0:
            # A playable stream without a verified identity is a distinct
            # causal debt. Present it to the Brain as an identity gap even
            # when aggregate fixture health is green for one lane.
            override = True
            failure_class = "content_identity_gap"
            reason = "live_playable_without_verified_identity"
        elif status != "healthy":
            failure_class = (brainstorm_failure_class(root, provider) if use_brain_adapter else "") or live_failure_class(live)
            if failure_class:
                override = True
                reason = "live_failure_requires_provider_guidance"
            else:
                reason = "no_recognized_provider_failure_class"
    census = load(root / "automation" / "provider-census-status.json")
    if not isinstance(census, dict):
        raise ValueError("census status must be an object")
    target = None
    for candidate in census.get("providers") or []:
        if isinstance(candidate, dict) and canon(candidate.get("provider")) == provider:
            target = candidate
            break
    if target is None:
        # The fresh active-census can omit lifecycle-disabled providers. Keep
        # the disabled recovery path usable from the durable recovery queue,
        # without mutating the production census.
        queue_path = root / "automation" / "provider-disabled-recovery-queue.json"
        queue = load(queue_path) if queue_path.is_file() else {}
        queue_row = next(
            (
                row for row in queue.get("providers") or []
                if isinstance(row, dict) and canon(row.get("provider") or row.get("id")) == provider
            ),
            None,
        )
        if queue_row is None:
            raise ValueError(f"{provider}: census row is missing")
        target = {**queue_row, "provider": provider, "status": "DISABLED"}
        census = {**census, "providers": [*(census.get("providers") or []), target]}
    if canon(target.get("status")) != "disabled":
        raise ValueError(f"{provider}: recovery census view only applies to disabled providers")
    if override:
        target = dict(target)
        target["status"] = "CURRENT FAILURE"
        target["failureClass"] = failure_class
        target["brainCheckRequired"] = True
        rows = [
            target if isinstance(candidate, dict) and canon(candidate.get("provider")) == provider else candidate
            for candidate in census.get("providers") or []
        ]
        census = {**census, "providers": rows}
    make_shadow_root(root, output_root, census, source_sha)
    return {
        "provider": provider,
        "override": override,
        "failureClass": failure_class,
        "reason": reason,
        "healthStatus": status,
        "playable": playable,
        "shadowRoot": str(output_root.resolve()),
        "proofAuthority": False,
        "publicationAuthority": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--provider", required=True)
    parser.add_argument("--live-evidence", type=Path, required=True)
    parser.add_argument("--health", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--use-brain-adapter", action="store_true")
    args = parser.parse_args()
    result = prepare(
        args.root,
        args.provider,
        args.live_evidence,
        args.health,
        args.output_root,
        use_brain_adapter=bool(args.use_brain_adapter),
    )
    print(
        "FIELD_DISABLED_RECOVERY_BRAIN_CENSUS",
        f"provider={result['provider']}",
        f"override={str(result['override']).lower()}",
        f"status={'current_failure' if result['override'] else 'disabled'}",
        f"failure_class={result['failureClass'] or 'none'}",
        f"reason={result['reason']}",
        "publication=false",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
