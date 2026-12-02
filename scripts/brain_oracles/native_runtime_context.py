#!/usr/bin/env python3
"""Source-byte-bound Node/official-NuvioTV context differential for Brain.

A Node worker going 1->0 without TMDB proves its host bootstrap requirement.
It does NOT prove why the official Android runtime (which had a configured
TMDB credential) returned zero. Only independently observed official native
zero plus a sanitized connection error can open a non-mutating client/network
diagnostic frontier. Never promote provider JS or media playback from this.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,95}")
FIXTURE = re.compile(r"[a-z0-9][a-z0-9-]{0,95}")
SHA40 = re.compile(r"[0-9a-f]{40}")
SHA64 = re.compile(r"[0-9a-f]{64}")
RUN = re.compile(r"[0-9]{7,16}")
FLAGS = ("proofAuthority", "publicationAuthority",
         "nativePlaybackAuthority", "providerMutationAuthority")


def selected(root: Path, manifest: dict[str, Any],
             native: dict[str, Any], memory: dict[str, Any]) -> dict[str, dict[str, Any]]:
    if (memory.get("schemaVersion") != 1
        or memory.get("authority") !=
            "exact-source-node-metadata-versus-official-android-tv-diagnostic-only"
        or any(memory.get(flag) is not False for flag in FLAGS)):
        return {}
    if (native.get("schemaVersion") != 1
        or native.get("authority") != "official-android-tv-emulator-diagnostic-only"
        or any(native.get(flag) is not False for flag in FLAGS)):
        return {}
    root = root.resolve()
    providers = {}
    for entry in manifest.get("scrapers") or []:
        if not isinstance(entry, dict) or entry.get("enabled") is not True:
            continue
        pid = str(entry.get("id") or "").lower()
        if not ID.fullmatch(pid) or pid in providers:
            continue
        path = (root / str(entry.get("filename") or "")).resolve()
        try:
            parts = path.relative_to(root).parts
        except ValueError:
            continue
        if not parts or parts[0] != "providers" or not path.is_file():
            continue
        providers[pid] = hashlib.sha256(path.read_bytes()).hexdigest()

    frontier: dict[str, dict[str, Any]] = {}
    for prior in (memory.get("rows") or [])[:50]:
        if not isinstance(prior, dict):
            continue
        provider = str(prior.get("provider") or "").lower()
        fixture = str(prior.get("fixture") or "")
        digest = str(prior.get("providerArtifactSha256") or "")
        source = str(prior.get("sourceNiakvioSha") or "")
        node_run = str(prior.get("nodeRunId") or "")
        native_run = str(prior.get("nativeRunId") or "")
        if not (ID.fullmatch(provider) and FIXTURE.fullmatch(fixture)
                and SHA64.fullmatch(digest) and providers.get(provider) == digest
                and SHA40.fullmatch(source) and RUN.fullmatch(node_run)
                and RUN.fullmatch(native_run)):
            continue
        if (any(prior.get(flag) is not False for flag in FLAGS)
            or prior.get("rawAddressRetained") is not False
            or prior.get("headersRetained") is not False
            or prior.get("bodyRetained") is not False
            or prior.get("nodeTmdbConfigured") is not True
            or prior.get("nodeCausalClass") != "title_metadata_bootstrap_required"
            or prior.get("nodeWithTmdbStreams") not in range(1, 41)
            or prior.get("nodeWithoutTmdbStreams") != 0
            or prior.get("nativeTmdbConfigured") is not True
            or prior.get("observedNativeFailureCategory") != "connection_error"
            or prior.get("nativeSelected") is not True
            or prior.get("nativeReturnedZero") is not True):
            continue
        native_matches = [
            row for row in (native.get("rows") or [])[:300]
            if isinstance(row, dict)
            and row.get("provider") == provider
            and row.get("fixture") == fixture
            and row.get("providerArtifactSha256") == digest
            and str(row.get("nativeRunId")) == native_run
            and row.get("appSelected") is True
            and row.get("nativeExtractionZeroObserved") is True
            and "connection_error" in (row.get("nativeRuntimeUnattributedCategories") or [])
            and all(row.get(flag) is False for flag in FLAGS)
        ]
        if len(native_matches) != 1:
            continue
        frontier[provider] = {
            "provider": provider,
            "fixture": fixture,
            "providerArtifactSha256": digest,
            "nodeRunId": node_run,
            "nativeRunId": native_run,
            "nodeTmdbDependencyProven": True,
            "nativeClientNetworkErrorObserved": True,
            "nativeErrorCategory": "connection_error",
            "targetLayer": "client_runtime_or_network",
            "nextExperiment": "same_host_request_native_okhttp_dns_tls_transport",
            "notProven": [
                "specific_failed_host_or_request",
                "android_tmdb_failure_causality",
                "provider_script_fault",
                "correct_media_display",
            ],
            "providerMutationEligible": False,
            "proofAuthority": False,
            "publicationAuthority": False,
            "nativePlaybackAuthority": False,
        }
    return frontier
