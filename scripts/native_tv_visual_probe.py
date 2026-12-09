#!/usr/bin/env python3
"""Non-authoritative visual diagnostics for official NuvioTV screenshots.

Reports suspected cross-work visual reuse, NOT content identity or decoder proof.
Uses only Python stdlib. Never stores screenshots, stream URLs, cookies or tokens
in the JSON diagnosis; original screenshots remain in the native artifact.
"""
import argparse
import base64
import json
import math
import re
import struct
import zlib
from pathlib import Path

PNG_SIGNATURE = b'\x89PNG\r\n\x1a\n'
MAX_PIXELS = 4096 * 2160
MAX_DECODED = 40 * 1024 * 1024


def inspect_png(path):
    with path.open('rb') as src:
        data = src.read(32 * 1024 * 1024 + 1)
    if len(data) > 32 * 1024 * 1024 or not data.startswith(PNG_SIGNATURE):
        raise ValueError('invalid_png')
    offset, idat, meta = 8, [], None
    while offset + 12 <= len(data):
        size = struct.unpack_from('>I', data, offset)[0]
        if size > 32 * 1024 * 1024 or offset + 12 + size > len(data):
            raise ValueError('invalid_chunk')
        kind = data[offset + 4:offset + 8]
        payload = data[offset + 8:offset + 8 + size]
        if zlib.crc32(kind + payload) & 0xffffffff != struct.unpack_from('>I', data, offset + 8 + size)[0]:
            raise ValueError('invalid_crc')
        offset += 12 + size
        if kind == b'IHDR':
            if size != 13:
                raise ValueError('invalid_header')
            width, height, depth, typ, compression, filtering, interlace = struct.unpack('>IIBBBBB', payload)
            if (width < 40 or height < 40 or width * height > MAX_PIXELS or depth != 8
                    or typ not in (2, 6) or any((compression, filtering, interlace))):
                raise ValueError('unsupported_png')
            meta = width, height, 3 if typ == 2 else 4
        elif kind == b'IDAT':
            idat.append(payload)
        elif kind == b'IEND':
            break
    if not meta or not idat:
        raise ValueError('missing_image')
    width, height, bpp = meta
    row_size = width * bpp
    expected = height * (row_size + 1)
    if expected > MAX_DECODED:
        raise ValueError('oversized_image')
    inflater = zlib.decompressobj()
    raw = inflater.decompress(b''.join(idat), expected + 1)
    if len(raw) != expected or not inflater.eof or inflater.unconsumed_tail:
        raise ValueError('invalid_image_data')
    previous = bytearray(row_size)
    offset, total, active, brightness = 0, 0, 0, 0
    whole_hist, active_hist = [0] * 512, [0] * 512
    # Pixel-aligned, bounded samples exist only in process memory. A palette
    # histogram alone cannot distinguish the same static UI/thumbnail from
    # moving media across distinct works.
    temporal_grid = []
    # Fixed normalized player-region samples permit comparison between the
    # official full-screen player capture and the private video SurfaceView,
    # whose native PNG dimensions commonly differ. Pixel arrays are in-memory
    # only and are excluded from persisted diagnostic JSON.
    norm_x = [int(width * (.08 + .84 * (i + .5) / 16)) for i in range(16)]
    norm_y = [int(height * (.15 + .62 * (i + .5) / 9)) for i in range(9)]
    norm_rows = set(norm_y)
    normalized_grid = []
    for y in range(height):
        filt = raw[offset]
        row = bytearray(raw[offset + 1:offset + row_size + 1])
        offset += row_size + 1
        if filt > 4:
            raise ValueError('unsupported_filter')
        if filt:
            for i in range(row_size):
                left = row[i-bpp] if i >= bpp else 0
                above = previous[i]
                upper_left = previous[i-bpp] if i >= bpp else 0
                if filt == 1:
                    predictor = left
                elif filt == 2:
                    predictor = above
                elif filt == 3:
                    predictor = (left + above) // 2
                else:
                    p = left + above - upper_left
                    distances = (abs(p-left), abs(p-above), abs(p-upper_left))
                    predictor = (left, above, upper_left)[distances.index(min(distances))]
                row[i] = (row[i] + predictor) & 255
        previous = row
        if y in norm_rows:
            for x in norm_x:
                index = x * bpp
                normalized_grid.append(tuple(row[index:index + 3]))
        if y < int(.15 * height) or y >= int(.77 * height) or y % 22:
            continue
        for x in range(int(.08 * width), int(.92 * width), 22):
            i = x * bpp
            r, g, b = row[i:i+3]
            temporal_grid.append((r, g, b))
            index = (r >> 5) * 64 + (g >> 5) * 8 + (b >> 5)
            whole_hist[index] += 1
            total += 1
            brightness += (r + g + b) / 3
            if max(r, g, b) > 40:
                active += 1
                active_hist[index] += 1
    if not total:
        raise ValueError('no_samples')
    return {
        'activeFraction': round(active / total, 4),
        'meanBrightness': round(brightness / total, 2),
        'observability': 'visible_scene_candidate' if active / total >= .1 else 'low_visual_information',
        '_whole': whole_hist, '_active': active_hist,
        '_temporal_grid': temporal_grid, '_dimensions': (width, height),
        '_normalized_grid': normalized_grid,
    }


def cross_capture_change(live, surface):
    """Two *different* in-player image sources show visible different scenes.

    A media picture in both capture sources is more informative than a black
    splash -> picture transition, but this is diagnostic only: a changed UI,
    subtitle or overlay could still account for some differences, and source
    title/episode identity and terminal decoding remain independently gated.
    """
    left, right = live.get('_normalized_grid'), surface.get('_normalized_grid')
    if (not left or not right or len(left) != 16 * 9 or len(right) != len(left)
            or live.get('observability') != 'visible_scene_candidate'
            or surface.get('observability') != 'visible_scene_candidate'):
        return {
            'crossCaptureVisualState': 'unavailable',
            'crossCaptureChangedFraction': None, 'crossCaptureMeanDelta': None,
        }
    moved, total = 0, 0
    for a, b in zip(left, right):
        d = tuple(abs(x - y) for x, y in zip(a, b))
        total += sum(d)
        if max(d) >= 24 and sum(d) >= 45:
            moved += 1
    fraction = moved / len(left)
    mean = total / (3 * len(left))
    state = (
        'cross_capture_visible_change_candidate'
        if fraction >= .15 and mean >= 8 else
        'cross_capture_static_or_low_change'
    )
    return {
        'crossCaptureVisualState': state,
        'crossCaptureChangedFraction': round(fraction, 4),
        'crossCaptureMeanDelta': round(mean, 2),
    }


def temporal_change(first, second):
    """Classify temporal *visual* changes, not decoding or media identity.

    Pixel samples are compared at exact coordinates from two UIAutomator
    captures inside the same official Player activity. Neither an isolated
    bright still nor a splash -> picture transition proves moving video.
    """
    left, right = first.get('_temporal_grid'), second.get('_temporal_grid')
    if (not left or not right or len(left) != len(right)
            or first.get('_dimensions') != second.get('_dimensions')):
        return {'temporalState': 'unavailable',
                'temporalChangedFraction': None, 'temporalMeanDelta': None}
    moved = 0
    delta = 0
    for a, b in zip(left, right):
        d = tuple(abs(x-y) for x, y in zip(a, b))
        delta += sum(d)
        if max(d) >= 24 and sum(d) >= 45:
            moved += 1
    fraction = moved / len(left)
    mean = delta / (3 * len(left))
    first_visible = first.get('observability') == 'visible_scene_candidate'
    second_visible = second.get('observability') == 'visible_scene_candidate'
    if fraction < .04 or mean < 3:
        state = 'static_or_low_change'
    elif first_visible and second_visible:
        state = 'changing_visible_scene_candidate'
    elif not first_visible and second_visible:
        state = 'transition_into_visible_scene_unverified'
    else:
        state = 'visual_transition_unverified'
    return {
        'temporalState': state,
        'temporalChangedFraction': round(fraction, 4),
        'temporalMeanDelta': round(mean, 2),
    }


def similarity(a, b):
    dot = sum(x*y for x, y in zip(a, b))
    squared_a, squared_b = sum(x*x for x in a), sum(y*y for y in b)
    return dot / math.sqrt(squared_a * squared_b) if squared_a and squared_b else 0.0


def observed_duration(log_file, fixture, provider):
    """Only a ready terminal from this exact fixture/provider binds a screenshot.

    A retained surface or a previous fixture's player may still be visible on
    Android TV after the current provider returns zero streams.
    """
    try:
        lines = log_file.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return None
    values = []
    for line in lines:
        if ('FIELD_NATIVE_PLAYER ' not in line
                or not re.search(r'\bclient=tv(?=\s|$)', line)
                or not re.search(r'\bstate=ready(?=\s|$)', line)):
            continue
        fixture_match = re.search(r'\bfixture=([a-z0-9][a-z0-9-]{0,80})(?=\s|$)', line)
        provider_match = re.search(r'\bprovider64=([A-Za-z0-9+/_=-]{4,180})(?=\s|$)', line)
        duration_match = re.search(r'\bduration_seconds=([0-9]{1,6}(?:\.[0-9]{1,6})?)(?=\s|$)', line)
        if not fixture_match or fixture_match.group(1) != fixture or not provider_match or not duration_match:
            continue
        try:
            raw = provider_match.group(1).replace('-', '+').replace('_', '/')
            name = base64.b64decode(raw + '=' * (-len(raw) % 4), validate=True).decode('utf-8')
        except (ValueError, UnicodeDecodeError, base64.binascii.Error):
            continue
        if name.casefold() != provider.casefold():
            continue
        value = float(duration_match.group(1))
        if .001 < value < 500000 and math.isfinite(value):
            values.append(round(value, 3))
    # Multiple attempts require a per-attempt screenshot-to-player join;
    # fail closed rather than borrowing a later player result.
    return values[0] if len(values) == 1 else None


def observed_foreground_owner(log_file, screenshot_name):
    """Bind one bounded post-capture activity witness to this exact PNG.

    An unknown/absent owner is *not* NuvioTV proof. A known foreign app is
    strong grounds to exclude its framebuffer from content comparisons.
    """
    try:
        lines = log_file.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return 'not_observed'
    found = []
    for line in lines:
        if ('FIELD_NATIVE_FRONTEND_FOCUS client=tv phase=player-result ' not in line
                or 'observer=bounded_adb_dumpsys' not in line
                or 'proof_authority=false' not in line
                or 'publication_authority=false' not in line
                or 'raw_title_retained=false' not in line):
            continue
        match = re.search(
            r'\bscreenshot=(tv-[0-9]{8}T[0-9]{6}Z-player-result\.png) '
            r'owner=(official_app_foreground|foreign_app_foreground|unknown)(?=\s|$)', line)
        if match and match.group(1) == screenshot_name:
            found.append(match.group(2))
    # Duplicate witnesses can be created by overlapping attempts: never
    # select the convenient one to classify a possibly foreign framebuffer.
    return found[0] if len(found) == 1 else ('unknown' if found else 'not_observed')


def in_player_capture_count(log_file, fixture):
    """Match both the official in-activity capture and exported PNG receipts.

    The post-test `player-result` screenshot can be Android TV Launcher after
    PlayerActivity.finish(). It must never be treated as media picture proof.
    """
    try:
        lines = log_file.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return 0
    captured, exported = [], []
    for line in lines:
        if ('FIELD_NATIVE_PLAYER_LIVE_CAPTURE ' in line and
                re.search(r'\bclient=tv(?=\s|$)', line) and
                re.search(r'\bduring_player=true(?=\s|$)', line) and
                re.search(r'\bproof_authority=false(?=\s|$)', line)):
            match = re.search(r'\bfixture=([a-z0-9][a-z0-9-]{0,80}) frames=([0-2])(?=\s|$)', line)
            if match and match.group(1) == fixture:
                captured.append(int(match.group(2)))
        if ('FIELD_NATIVE_PLAYER_VISIBLE_ARTIFACT ' in line and
                re.search(r'\bclient=tv(?=\s|$)', line) and
                re.search(r'\bsource=inside_production_player(?=\s|$)', line) and
                re.search(r'\bproof_authority=false(?=\s|$)', line)):
            match = re.search(r'\bfixture=([a-z0-9][a-z0-9-]{0,80}) frames=([0-2])(?=\s|$)', line)
            if match and match.group(1) == fixture:
                exported.append(int(match.group(2)))
    return 2 if captured == [2] and exported == [2] else 0


def in_player_surface_capture_count(log_file, fixture):
    """Match native PixelCopy and independent app-private export proof.

    The proof only binds an image to a source-scoped official SurfaceView.
    It cannot assert decoded media, motion, audio, S/E or correct title.
    """
    try:
        lines = log_file.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return 0
    captured, exported, validated = [], [], []
    for line in lines:
        if 'FIELD_NATIVE_SURFACE_FRAME_CAPTURE ' in line:
            f = dict(re.findall(r'([a-z0-9_]+)=([^\s]+)', line[line.index('FIELD_NATIVE_SURFACE_FRAME_CAPTURE '):]))
            if (f.get('client') == 'tv' and f.get('fixture') == fixture
                    and f.get('source') == 'official_player_surface_pixelcopy'
                    and f.get('frames') == '2' and f.get('status') == 'copied'
                    and f.get('during_player') == 'true'
                    and f.get('proof_authority') == 'false'
                    and f.get('publication_authority') == 'false'):
                captured.append(2)
        elif 'FIELD_NATIVE_SURFACE_FRAME_EXPORT ' in line:
            f = dict(re.findall(r'([a-z0-9_]+)=([^\s]+)', line[line.index('FIELD_NATIVE_SURFACE_FRAME_EXPORT '):]))
            if (f.get('client') == 'tv' and f.get('fixture') == fixture
                    and f.get('source') == 'official_player_surface_pixelcopy'
                    and f.get('frames') == '2' and f.get('status') == 'exported'
                    and f.get('proof_authority') == 'false'
                    and f.get('publication_authority') == 'false'):
                exported.append(2)
        elif 'FIELD_NATIVE_SURFACE_VISIBLE_ARTIFACT ' in line:
            f = dict(re.findall(r'([a-z0-9_]+)=([^\s]+)', line[line.index('FIELD_NATIVE_SURFACE_VISIBLE_ARTIFACT '):]))
            if (f.get('client') == 'tv' and f.get('fixture') == fixture
                    and f.get('source') == 'official_player_surface_pixelcopy'
                    and f.get('frames') == '2'
                    and f.get('state') == 'app_private_pixelcopy_pair'
                    and f.get('proof_authority') == 'false'
                    and f.get('publication_authority') == 'false'
                    and f.get('provider_mutation_allowed') == 'false'
                    and f.get('raw_address_retained') == 'false'):
                validated.append(2)
    return 2 if captured == [2] and exported and validated == [2] else 0


def diagnose(root, logs_dir, provider):
    observations = []
    for folder in sorted(root.iterdir()):
        if not folder.is_dir() or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,80}', folder.name):
            continue
        frames = sorted(folder.glob('tv-*-player-result.png'))
        live_frames = [folder / f'official-player-live-{index}.png' for index in (0, 1)]
        surface_frames = [folder / f'official-video-surface-{index}.png' for index in (0, 1)]
        if (not frames and not any(frame.is_file() for frame in live_frames)
                and not any(frame.is_file() for frame in surface_frames)):
            continue
        fixture_log = logs_dir / f'tv-native-corpus-{folder.name}.log'
        duration = observed_duration(fixture_log, folder.name, provider)
        verified_live = duration is not None and in_player_capture_count(fixture_log, folder.name) == 2
        verified_surface = (duration is not None
            and in_player_surface_capture_count(fixture_log, folder.name) == 2)
        capture_source = 'post_terminal_nonproof'
        foreground = 'not_observed'
        result = {'observability': 'missing_in_player_frame',
                  'activeFraction': None, 'meanBrightness': None,
                  '_whole': [], '_active': [], '_temporal_grid': [], '_dimensions': None}
        temporal = {'temporalState': 'unavailable',
                    'temporalChangedFraction': None, 'temporalMeanDelta': None}
        cross_capture = {
            'crossCaptureVisualState': 'unavailable',
            'crossCaptureChangedFraction': None, 'crossCaptureMeanDelta': None,
        }
        if verified_live and verified_surface:
            # Only exact-fixture official in-player receipts allow this
            # independent second-image comparison. Never borrow a post-test
            # screenshot, an unknown foreground or another fixture.
            try:
                cross_capture = cross_capture_change(
                    inspect_png(live_frames[1]), inspect_png(surface_frames[1])
                )
            except (ValueError, OSError, zlib.error, IndexError, struct.error):
                pass
        if verified_live or verified_surface:
            capture_source = ('official_player_surface_pixelcopy'
                              if verified_surface else 'official_player_live')
            foreground = 'in_player_video_surface' if verified_surface else 'in_player_activity'
            samples = []
            for frame in (surface_frames if verified_surface else live_frames):
                try:
                    samples.append(inspect_png(frame))
                except (ValueError, OSError, zlib.error, IndexError, struct.error):
                    samples.append({'observability': 'invalid_or_unsupported_png',
                                    'activeFraction': None, 'meanBrightness': None,
                                    '_whole': [], '_active': [], '_temporal_grid': [], '_dimensions': None})
            if all(sample['observability'] != 'invalid_or_unsupported_png' for sample in samples):
                temporal = temporal_change(samples[0], samples[1])
                result = next((sample for sample in reversed(samples)
                               if sample['observability'] == 'visible_scene_candidate'),
                              samples[-1])
            else:
                result = samples[-1]
                result['observability'] = 'invalid_or_unsupported_png'
        elif frames:
            # Even a correct foreground package AFTER screencap does not
            # establish ownership of video pixels while ExoPlayer was active.
            # Keep only safe negative evidence, never reuse the screenshot
            # for cross-work similarity or content certification.
            foreground = observed_foreground_owner(fixture_log, frames[-1].name)
            if duration is None:
                reason = 'unbound_to_current_fixture'
            elif foreground == 'foreign_app_foreground':
                reason = 'foreign_app_surface'
            else:
                reason = 'post_terminal_capture_unverified'
            result['observability'] = reason
        if result['observability'] == 'visible_scene_candidate' and duration is None:
            result['observability'] = 'unbound_to_current_fixture'
        observations.append({
            'fixture': folder.name,
            'durationSeconds': duration,
            'foregroundOwner': foreground,
            'captureSource': capture_source,
            'inPlayerFrames': 2 if verified_live or verified_surface else 0,
            **temporal,
            **cross_capture,
            **result,
        })
    pairs = []
    for i, first in enumerate(observations):
        for second in observations[i+1:]:
            if first['observability'] != 'visible_scene_candidate' or second['observability'] != 'visible_scene_candidate':
                continue
            # Repeated static UI decoration is not evidence that two works
            # returned the same moving video, regardless of color histogram.
            if (first['temporalState'] != 'changing_visible_scene_candidate'
                    or second['temporalState'] != 'changing_visible_scene_candidate'):
                continue
            first_duration, second_duration = first['durationSeconds'], second['durationSeconds']
            if first_duration is None or second_duration is None or abs(first_duration - second_duration) > .02:
                continue
            whole = similarity(first['_whole'], second['_whole'])
            colored = similarity(first['_active'], second['_active'])
            if whole >= .97 and colored >= .7:
                pairs.append({
                    'fixtureA': first['fixture'], 'fixtureB': second['fixture'],
                    'visualSimilarity': round(whole, 4),
                    'activeColorSimilarity': round(colored, 4),
                    'durationEqual': True,
                    'status': 'suspected_cross_work_visual_reuse',
                    'proofAuthority': False,
                })
    safe_observations = [
        {k: v for k, v in observation.items() if not k.startswith('_')}
        for observation in observations
    ]
    return {
        'schemaVersion': 1, 'provider': provider, 'scope': 'official-tv-diagnostic-only',
        'proofAuthority': False, 'publicationAuthority': False,
        'observations': safe_observations, 'suspectedPairs': pairs,
        'screenshotContentPersisted': False, 'rawAddressRetained': False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--logs-dir', type=Path, required=True)
    parser.add_argument('--provider', required=True)
    parser.add_argument('--output', type=Path, required=True)
    a = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,80}', a.provider):
        parser.error('invalid provider')
    report = diagnose(a.root, a.logs_dir, a.provider)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(report, indent=2, ensure_ascii=True) + '\n', encoding='utf-8')
    print(
        f"FIELD_NATIVE_VISUAL_DIAGNOSIS provider={a.provider} observed={len(report['observations'])} "
        f"suspected_pairs={len(report['suspectedPairs'])} publication_authority=false raw_address_retained=false"
    )
    # Forward the per-fixture visual frontier to the common Brain. Expose
    # only bounded enums and scalar fractions, never pixels/URLs and never a
    # claim of decoded video, correct title, or repair authority.
    for row in report['observations']:
        if (row['captureSource'] not in {'official_player_live',
                                          'official_player_surface_pixelcopy'}
                or row['inPlayerFrames'] != 2
                or row['temporalState'] == 'unavailable'):
            continue
        fraction = row['temporalChangedFraction']
        mean = row['temporalMeanDelta']
        if (type(fraction) is not float or type(mean) is not float
                or not math.isfinite(fraction) or not math.isfinite(mean)
                or not 0 <= fraction <= 1 or not 0 <= mean <= 255):
            continue
        print(
            f"FIELD_NATIVE_VISUAL_TEMPORAL provider={a.provider.lower()} fixture={row['fixture']} "
            f"state={row['temporalState']} in_player_frames=2 "
            f"changed_fraction={fraction:.4f} mean_delta={mean:.2f} "
            "proof_authority=false publication_authority=false "
            "provider_mutation_allowed=false raw_address_retained=false"
        )
    for row in report['observations']:
        if row.get('crossCaptureVisualState') != 'cross_capture_visible_change_candidate':
            continue
        fraction = row.get('crossCaptureChangedFraction')
        mean = row.get('crossCaptureMeanDelta')
        if type(fraction) is not float or type(mean) is not float:
            continue
        print(
            f"FIELD_NATIVE_VISUAL_CROSS_CAPTURE provider={a.provider.lower()} fixture={row['fixture']} "
            "state=cross_capture_visible_change_candidate sources=official_live_and_video_surface "
            f"changed_fraction={fraction:.4f} mean_delta={mean:.2f} "
            "media_decode_authority=false content_identity_authority=false "
            "proof_authority=false publication_authority=false "
            "provider_mutation_allowed=false raw_address_retained=false"
        )
    for row in report['suspectedPairs']:
        print(
            f"FIELD_NATIVE_VISUAL_REUSE_SUSPECT provider={a.provider} fixture_a={row['fixtureA']} "
            f"fixture_b={row['fixtureB']} whole_similarity={row['visualSimilarity']} "
            f"active_similarity={row['activeColorSimilarity']} duration_equal=true proof_authority=false"
        )


if __name__ == '__main__':
    main()
