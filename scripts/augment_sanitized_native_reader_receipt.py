#!/usr/bin/env python3
"""Derive exact official-TV HLS media-child receipts from EXISTING native logs.

Input is a previously downloaded, source-attested GitHub artifact; never replay
providers or access media. Add only an allowlisted diagnostic flag in the
sanitized Brain JSON. No URLs, hosts, credentials or identity certification.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
from pathlib import Path
from typing import Any

FIELDS = re.compile(r"([a-z0-9_]+)=([^\s]+)")
SAFE_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,95}\Z")
ALLOWED = {"movie", "tv", "anime"}
PLAYER = "FIELD_NATIVE_PLAYER "
TRANSPORT = "FIELD_NATIVE_TRANSPORT "


def marker_fields(line: str, marker: str) -> dict[str, str] | None:
    if line.startswith(marker):
        start = len(marker)
    else:
        prefix = re.match(r"^[VDIWEF]/NiakvioCorpus\([^\r\n]{1,48}\):\s*", line)
        if prefix is None or not line[prefix.end():].startswith(marker):
            return None
        start = prefix.end() + len(marker)
    # Do not treat arbitrary provider output or echoed shell command as an
    # official native event. The artifact origin is independently attested.
    return {match.group(1): match.group(2)
            for match in FIELDS.finditer(line[start:])}


def provider_id(raw: str) -> str:
    if not raw or len(raw) > 256 or not re.fullmatch(r"[A-Za-z0-9_-]+", raw):
        return ""
    try:
        padded = raw + "=" * ((4 - len(raw) % 4) % 4)
        value = base64.urlsafe_b64decode(padded).decode("utf-8").casefold()
        return value if SAFE_ID.fullmatch(value) else ""
    except (ValueError, UnicodeDecodeError, base64.binascii.Error):
        return ""


def receipt_key(f: dict[str, str]) -> tuple[str, str, str, int] | None:
    if f.get("client") != "tv" or f.get("route_mode") != "declared":
        return None
    provider = provider_id(f.get("provider64", ""))
    fixture = str(f.get("fixture") or "")
    lane = f.get("request_type")
    index = f.get("index")
    if not provider or not SAFE_ID.fullmatch(fixture) or lane not in ALLOWED:
        return None
    if not re.fullmatch(r"(?:0|[1-9][0-9]{0,2})", str(index or "")):
        return None
    return provider, fixture, lane, int(index)


def positive_int(value: str | None) -> int:
    return int(value) if value and re.fullmatch(r"[1-9][0-9]{0,5}", value) else 0


def admitted_receipts(log: str) -> set[tuple[str, str, str, int]]:
    transports: dict[tuple[str, str, str, int], list[bool]] = {}
    players: dict[tuple[str, str, str, int], list[bool]] = {}
    for line in log.splitlines():
        for marker, collection in ((PLAYER, players), (TRANSPORT, transports)):
            fields = marker_fields(line, marker)
            if fields is None:
                continue
            key = receipt_key(fields)
            if key is None:
                continue
            if marker == PLAYER:
                observed = (
                    fields.get("state") == "ready"
                    and fields.get("failure_stage") == "none"
                    and fields.get("production_surface") == "true"
                    and fields.get("diagnostic_played") == "true"
                    and positive_int(fields.get("video_width")) > 0
                    and positive_int(fields.get("video_height")) > 0
                )
            else:
                status = positive_int(fields.get("status"))
                observed = (
                    fields.get("state") == "ok" and fields.get("kind") == "hls"
                    and 200 <= status < 300 and fields.get("extm3u") == "true"
                    and fields.get("hls_child_kind") == "media"
                    and fields.get("hls_chain_reason") == "media_playlist_child"
                )
            collection.setdefault(key, []).append(observed)
    # Duplicate or contradictory native marker rows cannot promote evidence.
    return {key for key, rows in transports.items()
            if rows == [True] and players.get(key) == [True]}


def augment(report: dict[str, Any], log: str) -> int:
    if report.get("schemaVersion") != 5:
        return 0
    accepted = admitted_receipts(log)
    joins = report.get("nativeIdentityJoinDiagnostics")
    joins = joins if isinstance(joins, list) else []
    rows = report.get("observations")
    rows = rows if isinstance(rows, list) else []
    changed = 0
    for row in rows:
        if not isinstance(row, dict) or row.get("observationLayer") != "player":
            continue
        provider = str(row.get("provider") or "").casefold()
        fixture = str(row.get("fixture") or "")
        lane = row.get("requestType")
        index = row.get("index")
        if (
            row.get("client") != "tv" or row.get("routeMode") != "declared"
            or type(index) is not int or (provider, fixture, lane, index) not in accepted
            or row.get("state") != "ready" or row.get("failureStage") != "none"
            or row.get("playerVideoFormatObserved") is not True
            or row.get("independentTransportConflict") is True
        ):
            continue
        matching = [j for j in joins if isinstance(j, dict)
                    and j.get("client") == "tv" and j.get("provider") == provider
                    and j.get("fixture") == fixture and j.get("requestType") == lane]
        if len(matching) != 1:
            continue
        witness = matching[0]
        if (
            witness.get("complete") is not False
            or witness.get("blockingStage") != "stream_identity_unverified"
            or witness.get("nodeSourceIdentityConflicts") != 0
            or witness.get("diagnosticOnly") is not True
            or witness.get("publicationAuthority") is not False
            or witness.get("providerJsMutationAllowed") is not False
            or witness.get("rawAddressRetained") is not False
        ):
            continue
        if row.get("nativeMediaTransportKind") not in (
            None, "not_observed", "hls_media_child"
        ):
            continue
        if row.get("nativeMediaTransportKind") != "hls_media_child":
            row["nativeMediaTransportKind"] = "hls_media_child"
            changed += 1
    return changed


def process(root: Path) -> tuple[int, int]:
    if not root.is_dir():
        raise ValueError("missing native artifact folder")
    receipts = files = 0
    for path in sorted(root.rglob("tv-native-corpus-*-brain.json")):
        log_file = path.with_name(path.name.removesuffix("-brain.json") + ".log")
        if not log_file.is_file() or log_file.stat().st_size > 64 * 1024 * 1024:
            continue
        if path.stat().st_size > 2 * 1024 * 1024:
            continue
        report = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(report, dict):
            continue
        changed = augment(
            report, log_file.read_text(encoding="utf-8", errors="replace")
        )
        if changed:
            path.write_text(
                json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            receipts += changed
            files += 1
    return receipts, files


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--diagnostics-root", type=Path, required=True)
    args = ap.parse_args()
    receipts, files = process(args.diagnostics_root)
    print(
        f"FIELD_NATIVE_HISTORIC_HLS_RECEIPT_RECLASSIFIED receipts={receipts} files={files} "
        "diagnostic_only=true source_identity_certified=false provider_repairs=0"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
