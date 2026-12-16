#!/usr/bin/env python3
"""Compare official NuvioTV PixelCopy frames from two distinct providers.

Source-owned visual corroboration only. Not a correct-episode, native decoder,
provider-repair, or publication certificate. No URLs, frames or secrets retained.
"""
from __future__ import annotations

import argparse
import base64
import json
import math
import re
import tempfile
import zipfile
from pathlib import Path

from native_tv_visual_probe import inspect_png, temporal_change

PROVIDER = re.compile(r"[a-z0-9][a-z0-9-]{0,80}\Z")
FIXTURE = re.compile(r"[a-z0-9][a-z0-9-]{0,95}\Z")
SHA40 = re.compile(r"[0-9a-f]{40}\Z")
SHA64 = re.compile(r"[0-9a-f]{64}\Z")
FIELDS = re.compile(r"([a-z0-9_]+)=([^\s]+)", re.I)
MAX_MEMBER = 32 * 1024 * 1024


def member(archive: zipfile.ZipFile, name: str) -> bytes:
    if sum(info.filename == name for info in archive.infolist()) != 1:
        raise ValueError("ambiguous_artifact_member")
    info = archive.getinfo(name)
    if info.file_size < 1 or info.file_size > MAX_MEMBER:
        raise ValueError("unsafe_or_empty_artifact_member")
    with archive.open(info) as reader:
        data = reader.read(MAX_MEMBER + 1)
    if len(data) != info.file_size:
        raise ValueError("artifact_member_size_mismatch")
    return data


def lines_with_record(log: str, marker: str) -> list[dict[str, str]]:
    prefix = marker + " "
    return [dict(FIELDS.findall(line.split(prefix, 1)[1]))
            for line in log.splitlines() if prefix in line]


def provider_of(row: dict[str, str]) -> str:
    try:
        encoded = row.get("provider64", "")
        return base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode("utf-8").casefold()
    except (ValueError, UnicodeError):
        return ""


def frame(archive: zipfile.ZipFile, fixture: str, number: int) -> dict:
    data = member(archive, f"native-evidence/tv/{fixture}/official-video-surface-{number}.png")
    with tempfile.TemporaryDirectory(prefix="niakvio-visual-") as temp:
        image_path = Path(temp) / "frame.png"
        image_path.write_bytes(data)
        return inspect_png(image_path)


def witness(archive_path: Path, provider: str, fixture: str) -> dict:
    with zipfile.ZipFile(archive_path) as archive:
        proof = json.loads(member(archive, f"native-evidence/tv/{fixture}/provider-identity.json"))
        if (proof.get("schemaVersion") != 1 or proof.get("provider") != provider
                or proof.get("fixture") != fixture
                or proof.get("authority") != "current-byte-provider-identity-sidecar"
                or any(proof.get(key) is not False for key in (
                    "proofAuthority", "publicationAuthority", "nativePlaybackAuthority", "rawAddressRetained"))
                or not SHA40.fullmatch(str(proof.get("sourceNiakvioSha", "")))
                or not SHA64.fullmatch(str(proof.get("providerArtifactSha256", "")))):
            raise ValueError("unattested_published_provider_scope")
        log = member(archive, f"tv-native-corpus-{fixture}.log").decode("utf-8", errors="replace")
        if "FIELD_NATIVE_CANDIDATE_RUNTIME_BYTE_CHECK " in log:
            raise ValueError("candidate_oracle_not_published_byte_comparable")
        def scoped(marker):
            return [row for row in lines_with_record(log, marker)
                    if row.get("client") == "tv" and row.get("fixture") == fixture
                    and provider_of(row) == provider]
        load = scoped("FIELD_NATIVE_PROVIDER_LOAD_RESULT")
        result = scoped("FIELD_NATIVE_RESULT")
        player = scoped("FIELD_NATIVE_PLAYER")
        rows = scoped("FIELD_NATIVE_ROW")
        if (len(load) != 1 or load[0].get("metadata_match") != "true"
                or load[0].get("code_sha256") != proof["providerArtifactSha256"]
                or len(result) != 1 or int(result[0].get("count", "0")) < 1
                or not any(row.get("state") == "ready"
                           and row.get("engine") == "nuvio-tv-production"
                           and row.get("production_surface") == "true"
                           and row.get("diagnostic_played") == "true"
                           and int(row.get("video_width", "0")) > 0
                           and int(row.get("video_height", "0")) > 0 for row in player)
                or not rows):
            raise ValueError("native_player_or_published_bytes_not_attested")
        if not ("FIELD_NATIVE_SURFACE_FRAME_CAPTURE client=tv fixture=" + fixture in log
                and "source=official_player_surface_pixelcopy status=copied during_player=true" in log
                and "FIELD_NATIVE_SURFACE_VISIBLE_ARTIFACT client=tv fixture=" + fixture in log
                and "state=app_private_pixelcopy_pair" in log):
            raise ValueError("official_surface_frame_pair_missing")
        hosts = {row.get("host64", "") for row in rows if row.get("host64")}
        # Bind duration to exactly one READY terminal on this same fixture,
        # provider and official source. Two ambiguously selected players are
        # not allowed to donate a convenient matching duration.
        ready_durations = []
        for record in player:
            if (record.get("state") != "ready"
                    or record.get("engine") != "nuvio-tv-production"
                    or record.get("production_surface") != "true"):
                continue
            try:
                duration = float(record.get("duration_seconds", ""))
            except (TypeError, ValueError):
                continue
            if math.isfinite(duration) and 60 <= duration <= 43200:
                ready_durations.append(duration)
        native_duration = ready_durations[0] if len(ready_durations) == 1 else None
        before, after = frame(archive, fixture, 0), frame(archive, fixture, 1)
        transition = temporal_change(before, after)
        if (after.get("observability") != "visible_scene_candidate"
                or transition["temporalState"] not in (
                    "transition_into_visible_scene_unverified", "changing_visible_scene_candidate")):
            raise ValueError("no_visible_video_surface_transition")
        return {"sourceSha": proof["sourceNiakvioSha"], "providerSha": proof["providerArtifactSha256"],
                "hosts": hosts, "pixels": after["_normalized_grid"],
                "durationSeconds": native_duration,
                "visibility": after["activeFraction"], "transition": transition["temporalState"]}


def compare(left: Path, right: Path, left_provider: str, right_provider: str, fixture: str) -> dict:
    if not (PROVIDER.fullmatch(left_provider) and PROVIDER.fullmatch(right_provider)
            and FIXTURE.fullmatch(fixture) and left_provider != right_provider):
        raise ValueError("cross_provider_scope_must_be_distinct")
    a, b = witness(left, left_provider, fixture), witness(right, right_provider, fixture)
    if not a["hosts"] or not b["hosts"] or not a["hosts"].isdisjoint(b["hosts"]):
        raise ValueError("shared_media_host_cannot_claim_independent_backend")
    first, second = a["pixels"], b["pixels"]
    if len(first) != 144 or len(second) != len(first):
        raise ValueError("incompatible_video_surface_samples")
    differences = [abs(c-d) for lhs, rhs in zip(first, second) for c,d in zip(lhs,rhs)]
    rms = math.sqrt(sum(d*d for d in differences) / len(differences))
    changed = sum(max(abs(c-d) for c,d in zip(lhs,rhs)) > 24 for lhs,rhs in zip(first,second)) / len(first)
    same_scene = rms <= 12 and changed <= .08
    # Intro captures are not synchronized to the same movie millisecond.
    # Preserve the existing strict same-frame result; expose a *separate*
    # low-authority spatial-lightness correlation for diagnostic guidance.
    # Uniform / black / splash samples never count as a structure match.
    luma_a = [sum(rgb) / 3 for rgb in first]
    luma_b = [sum(rgb) / 3 for rgb in second]
    center_a = sum(luma_a) / len(luma_a)
    center_b = sum(luma_b) / len(luma_b)
    variance_a = sum((x-center_a)**2 for x in luma_a) / len(luma_a)
    variance_b = sum((x-center_b)**2 for x in luma_b) / len(luma_b)
    denominator = math.sqrt(sum((x-center_a)**2 for x in luma_a)
                            * sum((x-center_b)**2 for x in luma_b))
    correlation = (sum((x-center_a)*(y-center_b) for x,y in zip(luma_a,luma_b))
                   / denominator) if denominator else 0.0
    seconds_a,seconds_b = a["durationSeconds"],b["durationSeconds"]
    gap = abs(seconds_a-seconds_b) if seconds_a is not None and seconds_b is not None else None
    aligned_duration = gap is not None and gap <= 1.0 and a["sourceSha"] == b["sourceSha"]
    structure_candidate = (aligned_duration and variance_a >= 400 and variance_b >= 400
                           and correlation >= .70)
    return {
        "schemaVersion": 1, "authority": "cross_provider_visual_diagnostic_only",
        "client": "tv", "fixture": fixture,
        "providers": sorted((left_provider, right_provider)),
        "bothExactPublishedBytes": True,
        "differentSourceRevisions": a["sourceSha"] != b["sourceSha"],
        "differentObservedMediaHosts": True, "bothOfficialPlayerVisible": True,
        "sameVisibleSceneCandidate": same_scene,
        "sameSourceSnapshot": a["sourceSha"] == b["sourceSha"],
        "durationGapSeconds": round(gap, 3) if gap is not None else None,
        "nearEqualDurationCandidate": aligned_duration,
        "luminanceShapeCorrelation": round(correlation, 4),
        "timeOffsetVisualStructureCandidate": structure_candidate,
        "visualStructureAuthority": "diagnostic_only",
        "normalizedRgbRms": round(rms, 3),
        "significantSampleChangeFraction": round(changed, 4), "sampleCount": len(first),
        "nextEvidenceTool": "same_execution_source_episode_coordinate_join"
            if same_scene else "cross_work_segment_and_frame_identity",
        "contentIdentityCertified": False, "decodedWorkCertified": False,
        "nativePlaybackCertified": False, "providerRepairCertified": False,
        "publicationAuthority": False, "providerMutationAuthority": False,
        "artifactProvenanceAuthority": False, "rawAddressesRetained": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--left-artifact", type=Path, required=True)
    parser.add_argument("--right-artifact", type=Path, required=True)
    parser.add_argument("--left-provider", required=True)
    parser.add_argument("--right-provider", required=True)
    parser.add_argument("--fixture", required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = compare(args.left_artifact, args.right_artifact,
                     args.left_provider, args.right_provider, args.fixture)
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
