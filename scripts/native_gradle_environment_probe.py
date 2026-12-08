#!/usr/bin/env python3
"""Classify source-scoped Android TV Gradle dependency infra failures.

Reads the already-executed Gradle log, NEVER retries a media URL, and emits
only bounded enum facts. A 429 at Maven Central means native compilation did
not reach PluginManager, not that any provider returned zero or broke.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

SCOPE = re.compile(r"[a-z0-9][a-z0-9-]{0,95}\Z")
PROVIDER = re.compile(r"[a-z0-9][a-z0-9_-]{0,95}\Z")
# Inspect only the bounded tail, never persist raw logs or Maven addresses.
MAX_READ = 1024 * 1024
MAX_LOG_SIZE = 8 * 1024 * 1024
SOURCE_MARKERS = (
    "FIELD_NATIVE_CORPUS_BEGIN ",
    "FIELD_NATIVE_PROVIDER_LOAD_RESULT ",
    "FIELD_NATIVE_RESULT ",
    "FIELD_NATIVE_PLAYER ",
)


def classify(gradle_log: str, fixture_log: str, runtime_status: int) -> str:
    if runtime_status == 0:
        return "not_blocked"
    if any(marker in fixture_log for marker in SOURCE_MARKERS):
        # Even a failed Gradle command may have run the official client;
        # never call its provider nonexecuted when a terminal exists.
        return "native_execution_observed"
    if (
        "BUILD FAILED" in gradle_log
        and "Could not resolve" in gradle_log
        and re.search(r"Received status code 429 from server", gradle_log)
        and "repo.maven.apache.org/maven2/" in gradle_log
    ):
        return "gradle_dependency_http_429"
    return "unclassified_build_failure"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gradle-log", required=True, type=Path)
    parser.add_argument("--fixture-log", required=True, type=Path)
    parser.add_argument("--fixture", required=True)
    parser.add_argument("--provider", required=True)
    parser.add_argument("--runtime-status", required=True, type=int)
    args = parser.parse_args()
    provider = args.provider.lower()
    if not SCOPE.fullmatch(args.fixture) or not PROVIDER.fullmatch(provider):
        parser.error("invalid native route scope")
    if not 0 <= args.runtime_status <= 255:
        parser.error("invalid runtime status")
    try:
        if not (args.gradle_log.is_file() and args.fixture_log.is_file()):
            return
        if args.gradle_log.stat().st_size > MAX_LOG_SIZE:
            return
        with args.gradle_log.open("rb") as source:
            source.seek(max(0, args.gradle_log.stat().st_size - MAX_READ))
            gradle = source.read(MAX_READ).decode("utf-8", errors="replace")
        # No raw runtime/client/provider content enters an emitted marker.
        with args.fixture_log.open("rb") as source:
            source.seek(max(0, args.fixture_log.stat().st_size - MAX_READ))
            native = source.read(MAX_READ).decode("utf-8", errors="replace")
    except OSError:
        return
    cause = classify(gradle, native, args.runtime_status)
    if cause != "gradle_dependency_http_429":
        return
    print(
        f"FIELD_NATIVE_BUILD_BLOCK client=tv fixture={args.fixture} "
        f"provider={provider} phase=gradle_dependency_resolution "
        "cause=gradle_dependency_http_429 provider_executed=false "
        "source=actual_gradle_task proof_authority=false "
        "publication_authority=false provider_mutation_allowed=false "
        "raw_address_retained=false"
    )


if __name__ == "__main__":
    main()
