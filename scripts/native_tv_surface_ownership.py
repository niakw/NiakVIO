#!/usr/bin/env python3
"""Bind a private PixelCopy PNG pair to one official TV Player activity.

The two screenshots belong to the production NuvioTV Media3 SurfaceView.
A positive result is ONLY evidence that PixelCopy returned valid PNG bytes,
not proof of decoded video, correct content, episode identity, or playback.
"""
from __future__ import annotations

import argparse
import importlib.util
import re
from pathlib import Path

SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,80}\Z")


def tokens(line: str) -> dict[str, str]:
    return dict(re.findall(r"([a-z0-9_]+)=([^\s]+)", line))


def classify(log: Path, folder: Path, fixture: str) -> tuple[int, str]:
    try:
        # Logs are private diagnostics; never echo their source or content.
        if log.stat().st_size > 16 * 1024 * 1024:
            return 0, "oversized_log"
        records = log.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return 0, "missing_log"
    captured = []
    exported = []
    for line in records:
        if "FIELD_NATIVE_SURFACE_FRAME_CAPTURE " in line:
            f = tokens(line[line.index("FIELD_NATIVE_SURFACE_FRAME_CAPTURE "):])
            if f.get("client") != "tv" or f.get("fixture") != fixture:
                continue
            if (f.get("source") == "official_player_surface_pixelcopy"
                    and f.get("during_player") == "true"
                    and f.get("proof_authority") == "false"
                    and f.get("publication_authority") == "false"
                    and f.get("frames") in {"0", "1", "2"}
                    and f.get("status") in {
                        "copied", "surface_unavailable", "pixelcopy_timeout",
                        "pixelcopy_failed", "png_invalid", "invalid_scope",
                    }):
                captured.append((f["frames"], f["status"]))
        if "FIELD_NATIVE_SURFACE_FRAME_EXPORT " in line:
            f = tokens(line[line.index("FIELD_NATIVE_SURFACE_FRAME_EXPORT "):])
            if f.get("client") != "tv" or f.get("fixture") != fixture:
                continue
            if (f.get("source") == "official_player_surface_pixelcopy"
                    and f.get("proof_authority") == "false"
                    and f.get("publication_authority") == "false"
                    and f.get("frames") in {"0", "1", "2"}
                    and f.get("status") in {"exported", "unavailable"}):
                exported.append((f["frames"], f["status"]))
    # Exactly one official in-app status per fixture (no attempt ambiguity).
    if captured != [("2", "copied")]:
        return 0, "not_proven_inside_official_player"
    if ("2", "exported") not in exported:
        return 0, "not_exported_from_official_app"
    if not folder.is_dir():
        return 0, "missing_image_folder"
    module_file = Path(__file__).with_name("native_tv_visual_probe.py")
    spec = importlib.util.spec_from_file_location("niakvio_native_tv_visual_reader", module_file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for index in range(2):
        image = folder / f"official-video-surface-{index}.png"
        try:
            if not image.is_file() or image.stat().st_size > 32*1024*1024:
                return 0, "missing_or_invalid_png"
            sample = module.inspect_png(image)
            if sample["observability"] not in {"low_visual_information", "visible_scene_candidate"}:
                return 0, "missing_or_invalid_png"
        except (OSError, ValueError, IndexError, TypeError, RuntimeError, OverflowError):
            return 0, "missing_or_invalid_png"
    return 2, "app_private_pixelcopy_pair"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--fixture", required=True)
    args = parser.parse_args()
    if not SLUG.fullmatch(args.fixture):
        parser.error("invalid fixture scope")
    frames, state = classify(args.log, args.folder, args.fixture)
    print(
        f"FIELD_NATIVE_SURFACE_VISIBLE_ARTIFACT client=tv fixture={args.fixture} "
        f"frames={frames} source=official_player_surface_pixelcopy "
        f"state={state} proof_authority=false publication_authority=false "
        "provider_mutation_allowed=false raw_address_retained=false"
    )


if __name__ == "__main__":
    main()
