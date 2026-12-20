#!/usr/bin/env python3
"""Run one command with a bounded Cloudflare clearance file when needed.

The clearance is created in a private temporary file (0600), passed only through
NUVIO_CLOUDFLARE_CLEARANCE_FILE, and removed when the child exits. Cookie values
are never printed. A missing browser or a failed challenge stays fail-closed.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from cloudflare_runtime_clearance import (  # noqa: E402
    acquire_clearances,
    provider_needs_cloudflare_bypass,
    registry_provider_ids,
    write_clearance_file,
)
from provider_blocker_taxonomy import canon  # noqa: E402


def _providers(args: argparse.Namespace) -> list[str]:
    out: list[str] = []
    for raw in args.provider or []:
        provider = canon(raw)
        if provider and provider not in out:
            out.append(provider)
    if args.registry:
        try:
            registry = json.loads(Path(args.registry).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            registry = {}
        for provider in registry_provider_ids(registry):
            if provider and provider not in out:
                out.append(provider)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", action="append", default=[])
    parser.add_argument("--registry", default="")
    parser.add_argument("--max-providers", type=int, default=3)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = list(args.command or [])
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        parser.error("a command is required after --")

    providers = _providers(args)
    clearances: dict[str, dict] = {}
    for provider in providers:
        if not provider_needs_cloudflare_bypass(provider):
            continue
        one = acquire_clearances(
            [provider],
            max_providers=max(1, int(args.max_providers)),
        )
        clearances.update(one)
        clearance = one.get(provider)
        if clearance:
            print(
                "FIELD_CLOUDFLARE_CLEARANCE "
                f"provider={provider} status=cleared cookies={len(clearance.get('cookies') or [])} "
                f"via={clearance.get('via') or 'none'} proof_authority=false publication=false",
                file=sys.stderr,
                flush=True,
            )
        else:
            print(
                "FIELD_CLOUDFLARE_CLEARANCE "
                f"provider={provider} status=bypass-failed cookies=0 "
                "via=none proof_authority=false publication=false",
                file=sys.stderr,
                flush=True,
            )

    env = os.environ.copy()
    clearance_path: Path | None = None
    try:
        if clearances:
            clearance_path = write_clearance_file(clearances)
            env["NUVIO_CLOUDFLARE_CLEARANCE_FILE"] = str(clearance_path)
        else:
            env.pop("NUVIO_CLOUDFLARE_CLEARANCE_FILE", None)
        completed = subprocess.run(command, env=env, check=False)
        return int(completed.returncode)
    finally:
        if clearance_path is not None:
            try:
                clearance_path.unlink(missing_ok=True)
            except OSError:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
