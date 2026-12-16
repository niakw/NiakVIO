#!/usr/bin/env python3
"""Strict diagnostic-only cross-provider official surface corroboration."""
from __future__ import annotations

import base64
import importlib.util
import json
import struct
import tempfile
import zlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("cross", ROOT / "scripts/native_cross_provider_visual_pair.py")
import sys
sys.path.insert(0, str(ROOT / "scripts"))
mod = importlib.util.module_from_spec(spec)
assert spec.loader
spec.loader.exec_module(mod)

FIXTURE = "health-tv-1396-s1e1"


def png(scene: bool, variant: int) -> bytes:
    width, height = 160, 90
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            if scene:
                raw.extend(((x * 3 + variant) % 200 + 50, (y * 2 + variant) % 160 + 60,
                            (x // 2 + y // 2 + variant) % 130 + 50))
            else:
                raw.extend((0, 0, 0))
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def artifact(root, name: str, sha: str, host: str, variant: int, *,
             bad_digest=False, candidate=False, duration=3600.0,
             source_sha="a" * 40) -> Path:
    p = root / (name + ".zip")
    code_sha = "1" * 64 if bad_digest else sha
    b64 = base64.urlsafe_b64encode(name.encode()).decode().rstrip("=")
    host64 = base64.urlsafe_b64encode(host.encode()).decode().rstrip("=")
    log = "\n".join([
        f"FIELD_NATIVE_PROVIDER_LOAD_RESULT client=tv fixture={FIXTURE} provider64={b64} metadata_match=true code_sha256={code_sha}",
        f"FIELD_NATIVE_RESULT client=tv fixture={FIXTURE} provider64={b64} count=1",
        f"FIELD_NATIVE_ROW client=tv fixture={FIXTURE} provider64={b64} request_type=tv index=0 host64={host64} stream_sha256={'2'*64}",
        f"FIELD_NATIVE_PLAYER client=tv fixture={FIXTURE} provider64={b64} request_type=tv index=0 state=ready engine=nuvio-tv-production production_surface=true diagnostic_played=true video_width=1280 video_height=720 duration_seconds={duration}",
        f"FIELD_NATIVE_SURFACE_FRAME_CAPTURE client=tv fixture={FIXTURE} source=official_player_surface_pixelcopy status=copied during_player=true frames=2",
        f"FIELD_NATIVE_SURFACE_VISIBLE_ARTIFACT client=tv fixture={FIXTURE} state=app_private_pixelcopy_pair",
        "FIELD_NATIVE_CANDIDATE_RUNTIME_BYTE_CHECK client=tv" if candidate else "",
    ])
    sidecar = {
        "schemaVersion": 1, "authority": "current-byte-provider-identity-sidecar",
        "provider": name, "fixture": FIXTURE, "sourceNiakvioSha": source_sha,
        "providerArtifactSha256": sha,
        "proofAuthority": False, "publicationAuthority": False,
        "nativePlaybackAuthority": False, "rawAddressRetained": False,
    }
    prefix = f"native-evidence/tv/{FIXTURE}/"
    with zipfile.ZipFile(p, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(prefix + "provider-identity.json", json.dumps(sidecar))
        z.writestr(f"tv-native-corpus-{FIXTURE}.log", log)
        z.writestr(prefix + "official-video-surface-0.png", png(False, 0))
        z.writestr(prefix + "official-video-surface-1.png", png(True, variant))
    return p


with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    left = artifact(root, "first", "a" * 64, "left.example", 0)
    right = artifact(root, "second", "b" * 64, "right.example", 0)
    outcome = mod.compare(left, right, "first", "second", FIXTURE)
    assert outcome["sameVisibleSceneCandidate"] is True, outcome
    assert outcome["normalizedRgbRms"] == 0.0, outcome
    assert outcome["nearEqualDurationCandidate"] is True, outcome
    assert outcome["durationGapSeconds"] == 0, outcome
    assert outcome["sameSourceSnapshot"] is True, outcome
    assert outcome["timeOffsetVisualStructureCandidate"] is True, outcome
    assert outcome["visualStructureAuthority"] == "diagnostic_only", outcome
    assert outcome["sampleCount"] == 144
    assert outcome["nextEvidenceTool"] == "same_execution_source_episode_coordinate_join"
    assert all(outcome[k] is False for k in (
        "contentIdentityCertified", "decodedWorkCertified", "nativePlaybackCertified",
        "providerRepairCertified", "publicationAuthority", "providerMutationAuthority",
        "artifactProvenanceAuthority", "rawAddressesRetained"))
    assert not any(host in json.dumps(outcome) for host in ("left.example","right.example"))
    different = artifact(root, "second", "b"*64, "right.example", 105)
    diagnostic = mod.compare(left, different, "first", "second", FIXTURE)
    assert not diagnostic["sameVisibleSceneCandidate"] and diagnostic["normalizedRgbRms"] > 12
    assert diagnostic["nextEvidenceTool"] == "cross_work_segment_and_frame_identity"
    # Same spatial scene and native runtime can corroborate an introduction
    # even with color/time offset; it still has NO content-identity authority.
    assert diagnostic["nearEqualDurationCandidate"] is True
    # Duration equivalence alone must NOT turn an unrelated color/spatial
    # pattern into a corroborated visual structure; the strict scene and
    # time-offset candidates remain independent diagnostic axes.
    assert diagnostic["timeOffsetVisualStructureCandidate"] is False
    shifted = artifact(root, "second", "b"*64, "right.example", 0, duration=3650.0)
    off = mod.compare(left, shifted, "first", "second", FIXTURE)
    assert off["nearEqualDurationCandidate"] is False
    assert off["timeOffsetVisualStructureCandidate"] is False
    assert off["durationGapSeconds"] == 50
    shifted_sha = artifact(root, "second", "b"*64, "right.example", 0,
                           source_sha="c" * 40)
    foreign = mod.compare(left, shifted_sha, "first", "second", FIXTURE)
    assert foreign["sameSourceSnapshot"] is False
    assert foreign["nearEqualDurationCandidate"] is False
    assert foreign["timeOffsetVisualStructureCandidate"] is False
    # Similar frames across provider/CDN routes never become work ID, HLS
    # segment, or publication proof by themselves.
    assert all(foreign[k] is False for k in (
      "contentIdentityCertified", "decodedWorkCertified",
      "nativePlaybackCertified", "providerRepairCertified"))
    for label, kwargs in (
        ("wrong bundle", {"bad_digest": True}),
        ("diagnostic candidate", {"candidate": True}),
    ):
        bad = artifact(root, "second", "b"*64, "right.example", 0, **kwargs)
        try:
            mod.compare(left, bad, "first", "second", FIXTURE)
            raise AssertionError("incorrectly accepted " + label)
        except ValueError:
            pass
    missing_host = artifact(root, "second", "b"*64, "", 0)
    try:
        mod.compare(left, missing_host, "first", "second", FIXTURE)
        raise AssertionError("missing media host wrongly considered independent")
    except ValueError:
        pass
    shared = artifact(root, "second", "b"*64, "left.example", 0)
    try:
        mod.compare(left, shared, "first", "second", FIXTURE)
        raise AssertionError("same media host wrongly considered independent")
    except ValueError:
        pass
    try:
        mod.compare(left, left, "first", "first", FIXTURE)
        raise AssertionError("same provider wrongly considered a cross-provider corroboration")
    except ValueError:
        pass
print("native cross-provider published PixelCopy: match, mismatch, provenance, independent-host, no-certification checks passed")
