#!/usr/bin/env python3
"""Synthetic regression for the real native TV visual probe and Brain ingestion."""
import json
import os
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROBE = ROOT / 'scripts/native_tv_visual_probe.py'


def chunk(kind, payload):
    crc = zlib.crc32(kind + payload) & 0xffffffff
    return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', crc)


def fake_png(path, color, width=88, height=88):
    lines = []
    for y in range(height):
        scan = bytearray()
        for x in range(width):
            scan.extend(color(x, y))
        lines.append(b'\x00' + bytes(scan))
    head = struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', head) +
                     chunk(b'IDAT', zlib.compress(b''.join(lines))) + chunk(b'IEND', b''))


def fixture(images, logs, slug, color, duration):
    folder = images / slug
    folder.mkdir()
    fake_png(folder / 'tv-20261208T123456Z-player-result.png', color)
    screen = 'tv-20261208T123456Z-player-result.png'
    (logs / f'tv-native-corpus-{slug}.log').write_text(
        'I/NiakvioCorpus: FIELD_NATIVE_PLAYER client=tv fixture=' + slug +
        ' provider64=bmVrby1zYW1h duration_seconds=' + str(duration) + ' state=ready\n' +
        'FIELD_NATIVE_FRONTEND_FOCUS client=tv phase=player-result screenshot=' + screen +
        ' owner=official_app_foreground observer=bounded_adb_dumpsys ' +
        'proof_authority=false publication_authority=false raw_title_retained=false\n',
        encoding='utf8')


def live_fixture(images, logs, slug, color, duration, later_color=None):
    fixture(images, logs, slug, color, duration)
    folder = images / slug
    fake_png(folder / 'official-player-live-0.png', color)
    fake_png(folder / 'official-player-live-1.png', later_color or color)
    log = logs / f'tv-native-corpus-{slug}.log'
    with log.open('a', encoding='utf8') as stream:
        stream.write(
            f'FIELD_NATIVE_PLAYER_LIVE_CAPTURE client=tv fixture={slug} '
            'frames=2 during_player=true proof_authority=false\n'
            f'FIELD_NATIVE_PLAYER_VISIBLE_ARTIFACT client=tv fixture={slug} '
            'frames=2 source=inside_production_player proof_authority=false\n'
        )


def run():
    with tempfile.TemporaryDirectory(prefix='niakvio-visual-test-') as name:
        workspace = Path(name)
        images = workspace / 'native-evidence/tv'
        images.mkdir(parents=True)
        base = lambda x, y: (120, 75, 190) if (x + y) % 4 else (20, 200, 80)
        fixture(images, workspace, 'one', base, '1500.149')
        fixture(images, workspace, 'two', base, '1500.149')
        # A post-player result is NEVER media evidence, even when the app
        # reports READY and its package is foreground after capture.
        # Only the two app-private UIAutomator images taken before activity
        # teardown may contribute to a diagnostic visual comparison.
        # Identical COLOR HISTOGRAMS and timeline are not enough: the two
        # official in-activity frames must differ materially *within* each
        # fixture before alleging cross-work video-frame reuse.
        moving = lambda x, y: base(x+1, y)
        live_fixture(images, workspace, 'live-one', base, '1500.149', moving)
        live_fixture(images, workspace, 'live-two', base, '1500.149', moving)
        live_fixture(images, workspace, 'static-one', base, '1500.149')
        live_fixture(images, workspace, 'static-two', base, '1500.149')
        live_fixture(images, workspace, 'live-transition', lambda x, y: (0,0,0),
                     '1500.149', base)
        live_fixture(images, workspace, 'live-black', lambda x, y: (0, 0, 0), '1500.149')
        # Real official TV traces can contain both an in-player fullscreen
        # screenshot and a source-owned PixelCopy SurfaceView frame. The first
        # PixelCopy may be black while the fullscreen later snapshot and second
        # PixelCopy show DIFFERENT actual scenes. Compare their normalized
        # visible frames as diagnostic-only, never as decode or title authority.
        for slug, live_color, surface_color in [
            ('cross-visible', base, lambda x, y: (210, 15, 15)),
            ('cross-static', lambda x, y: (120, 75, 190),
             lambda x, y: (120, 75, 190)),
            ('cross-black', lambda x, y: (0, 0, 0), base),
        ]:
            live_fixture(images, workspace, slug, lambda x, y: (0, 0, 0),
                         '1500.149', live_color)
            folder = images / slug
            fake_png(folder / 'official-video-surface-0.png',
                     lambda x, y: (0, 0, 0), 176, 176)
            fake_png(folder / 'official-video-surface-1.png',
                     surface_color, 176, 176)
            with (workspace / f'tv-native-corpus-{slug}.log').open('a', encoding='utf8') as stream:
                stream.write(
                    f'FIELD_NATIVE_SURFACE_FRAME_CAPTURE client=tv fixture={slug} '
                    'frames=2 source=official_player_surface_pixelcopy status=copied '
                    'during_player=true proof_authority=false publication_authority=false\n'
                    f'FIELD_NATIVE_SURFACE_FRAME_EXPORT client=tv fixture={slug} '
                    'frames=2 source=official_player_surface_pixelcopy status=exported '
                    'proof_authority=false publication_authority=false\n'
                    f'FIELD_NATIVE_SURFACE_VISIBLE_ARTIFACT client=tv fixture={slug} '
                    'frames=2 source=official_player_surface_pixelcopy '
                    'state=app_private_pixelcopy_pair proof_authority=false '
                    'publication_authority=false provider_mutation_allowed=false '
                    'raw_address_retained=false\n'
                )
        live_fixture(images, workspace, 'live-bad', base, '1500.149')
        (images / 'live-bad/official-player-live-1.png').write_bytes(b'invalid')
        fixture(images, workspace, 'different-scene', lambda x, y: (210, 15, 15), '1500.149')
        fixture(images, workspace, 'different-duration', base, '1800.149')
        fixture(images, workspace, 'black-screen', lambda x, y: (0, 0, 0), '1500.149')
        # A previous fixture's video surface can still be visible on Android
        # while the current provider returns zero streams. Never join these.
        fixture(images, workspace, 'stale-surface', base, '1500.149')
        (workspace / 'tv-native-corpus-stale-surface.log').write_text(
            'FIELD_NATIVE_RESULT client=tv fixture=stale-surface count=0\\n',
            encoding='utf8')
        fixture(images, workspace, 'other-provider', base, '1500.149')
        (workspace / 'tv-native-corpus-other-provider.log').write_text(
            'FIELD_NATIVE_PLAYER client=tv fixture=other-provider '
            'provider64=cHVyc3RyZWFt state=ready duration_seconds=1500.149\\n',
            encoding='utf8')
        fixture(images, workspace, 'ambiguous-attempts', base, '1500.149')
        attempts = workspace / 'tv-native-corpus-ambiguous-attempts.log'
        attempts.write_text(attempts.read_text() * 2, encoding='utf8')
        # A screenshot can show a readable video-like image, even while the
        # active foreground has returned to the Android TV launcher.
        fixture(images, workspace, 'foreign-launcher', base, '1500.149')
        foreign_log = workspace / 'tv-native-corpus-foreign-launcher.log'
        foreign_log.write_text(foreign_log.read_text().replace(
            'owner=official_app_foreground', 'owner=foreign_app_foreground'))
        fixture(images, workspace, 'unowned-historical', base, '1500.149')
        unowned_log = workspace / 'tv-native-corpus-unowned-historical.log'
        unowned_log.write_text(unowned_log.read_text().splitlines()[0] + '\n')
        fixture(images, workspace, 'timed-out-foreground', base, '1500.149')
        timed_out = workspace / 'tv-native-corpus-timed-out-foreground.log'
        timed_out.write_text(timed_out.read_text().replace(
            'owner=official_app_foreground', 'owner=unknown'))
        bad = images / 'malformed-png'
        bad.mkdir()
        (bad / 'tv-20261208T123456Z-player-result.png').write_bytes(b'not-a-png')
        result_file = workspace / 'summary.json'
        process = subprocess.run(
            [sys.executable, str(PROBE), '--root', str(images),
             '--logs-dir', str(workspace), '--provider', 'neko-sama',
             '--output', str(result_file)], text=True, capture_output=True)
        assert process.returncode == 0, process.stderr
        report = json.loads(result_file.read_text())
        assert report['proofAuthority'] is False
        assert report['publicationAuthority'] is False
        assert report['rawAddressRetained'] is False
        assert len(report['observations']) == 22, report
        pairs = report['suspectedPairs']
        assert len(pairs) == 1, pairs
        assert {pairs[0]['fixtureA'], pairs[0]['fixtureB']} == {'live-one', 'live-two'}, pairs
        assert pairs[0]['proofAuthority'] is False
        assert 'FIELD_NATIVE_VISUAL_REUSE_SUSPECT' in process.stdout
        temporal_markers = [s for s in process.stdout.splitlines()
                            if s.startswith('FIELD_NATIVE_VISUAL_TEMPORAL ')]
        assert len(temporal_markers) == 9, temporal_markers
        assert any('fixture=live-one state=changing_visible_scene_candidate' in s
                   for s in temporal_markers)
        assert any('fixture=live-transition state=transition_into_visible_scene_unverified' in s
                   for s in temporal_markers)
        assert any('fixture=static-one state=static_or_low_change' in s
                   for s in temporal_markers)
        assert all('proof_authority=false' in s and 'publication_authority=false' in s
                   and 'provider_mutation_allowed=false' in s
                   and 'raw_address_retained=false' in s
                   for s in temporal_markers)
        assert 'official-player-live-0.png' not in process.stdout
        assert 'https:' not in process.stdout
        assert 'invalid_or_unsupported_png' in [x['observability'] for x in report['observations']]
        assert 'low_visual_information' in [x['observability'] for x in report['observations']]
        by_name = {x['fixture']: x for x in report['observations']}
        for name in ('stale-surface', 'other-provider', 'ambiguous-attempts'):
            assert by_name[name]['observability'] == 'unbound_to_current_fixture', by_name[name]
            assert by_name[name]['durationSeconds'] is None, by_name[name]
        assert by_name['one']['foregroundOwner'] == 'official_app_foreground'
        assert by_name['two']['foregroundOwner'] == 'official_app_foreground'
        assert by_name['one']['observability'] == 'post_terminal_capture_unverified'
        assert by_name['two']['observability'] == 'post_terminal_capture_unverified'
        for name in ('live-one', 'live-two'):
            assert by_name[name]['captureSource'] == 'official_player_live'
            assert by_name[name]['foregroundOwner'] == 'in_player_activity'
            assert by_name[name]['inPlayerFrames'] == 2
            assert by_name[name]['observability'] == 'visible_scene_candidate'
            assert by_name[name]['temporalState'] == 'changing_visible_scene_candidate'
            assert by_name[name]['temporalChangedFraction'] >= .04
            assert by_name[name]['temporalMeanDelta'] >= 3
        for name in ('static-one', 'static-two', 'live-black'):
            assert by_name[name]['temporalState'] == 'static_or_low_change'
        assert by_name['live-transition']['temporalState'] == 'transition_into_visible_scene_unverified'
        assert by_name['live-transition']['observability'] == 'visible_scene_candidate'
        assert by_name['live-transition']['temporalChangedFraction'] >= .04
        assert by_name['cross-visible']['temporalState'] == 'transition_into_visible_scene_unverified'
        assert by_name['cross-visible']['crossCaptureVisualState'] == 'cross_capture_visible_change_candidate'
        assert by_name['cross-visible']['crossCaptureChangedFraction'] >= .15
        assert by_name['cross-visible']['crossCaptureMeanDelta'] >= 8
        assert by_name['cross-static']['crossCaptureVisualState'] == 'cross_capture_static_or_low_change'
        assert by_name['cross-black']['crossCaptureVisualState'] == 'unavailable'
        cross_markers = [s for s in process.stdout.splitlines()
                         if s.startswith('FIELD_NATIVE_VISUAL_CROSS_CAPTURE ')]
        assert len(cross_markers) == 1, cross_markers
        assert 'fixture=cross-visible' in cross_markers[0]
        assert all(field in cross_markers[0] for field in (
            'media_decode_authority=false', 'content_identity_authority=false',
            'proof_authority=false', 'publication_authority=false',
            'provider_mutation_allowed=false', 'raw_address_retained=false',
        ))
        assert by_name['live-black']['observability'] == 'low_visual_information'
        assert by_name['live-bad']['observability'] == 'invalid_or_unsupported_png'
        assert by_name['live-bad']['temporalState'] == 'unavailable'
        assert by_name['foreign-launcher']['foregroundOwner'] == 'foreign_app_foreground'
        assert by_name['foreign-launcher']['observability'] == 'foreign_app_surface'
        assert by_name['unowned-historical']['foregroundOwner'] == 'not_observed'
        assert by_name['unowned-historical']['observability'] == 'post_terminal_capture_unverified'
        assert by_name['timed-out-foreground']['foregroundOwner'] == 'unknown'
        assert by_name['timed-out-foreground']['observability'] == 'post_terminal_capture_unverified'
        assert not report['screenshotContentPersisted']
        assert all(not set(o).intersection({'_whole', '_active', '_temporal_grid', '_dimensions'})
                   for o in report['observations'])
        assert all(o['temporalState'] in {
            'static_or_low_change', 'changing_visible_scene_candidate',
            'transition_into_visible_scene_unverified',
            'visual_transition_unverified', 'unavailable',
        } for o in report['observations'])
        # A non-moving app overlay may be colorful and have the same runtime.
        # It MUST NOT be characterized as cross-work video reuse.
        assert not any('static-' in item[key] for item in pairs
                       for key in ('fixtureA', 'fixtureB'))
        print('NATIVE_VISUAL_PROBE_TEST_OK fixtures=22 suspected_pairs=1 cross_capture_guarded=true static_same_color_rejected=true temporal_motion_scoped=true authority=false')

        # Pass markers through the ACTUAL Brain script, not a local reimplementation.
        # All rows are diagnostic-only; invalid decimals, booleans and duplicate
        # records must never create a second proof or a provider mutation plan.
        marker_file = workspace / 'visual-markers.log'
        valid = (
            'FIELD_NATIVE_VISUAL_REUSE_SUSPECT provider=neko-sama fixture_a=one '
            'fixture_b=two whole_similarity=0.9938 active_similarity=0.7637 '
            'duration_equal=true proof_authority=false'
        )
        marker_file.write_text('\n'.join([
            valid, valid.replace('fixture_a=one fixture_b=two', 'fixture_a=two fixture_b=one'),
            valid.replace('whole_similarity=0.9938', 'whole_similarity=NaN'),
            valid.replace('proof_authority=false', 'proof_authority=true'),
            valid.replace('active_similarity=0.7637', 'active_similarity=2'),
            valid.replace('duration_equal=true', 'duration_equal=false'),
            *temporal_markers,
            *cross_markers,
            cross_markers[0].replace('proof_authority=false','proof_authority=true'),
            cross_markers[0].replace('sources=official_live_and_video_surface','sources=untrusted'),
            cross_markers[0].replace('changed_fraction=0.','changed_fraction=NaN.'),
            'FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN provider=neko-sama fixture=cross-visible '
            'client=tv request_type=anime exact_provider_bytes=true exact_stream_join=false '
            'transport_verified=false complete=false native_streams=1 hash_correlations=0 '
            'blocking_stage=stream_identity_unverified raw_address_retained=false',
            'FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN provider=neko-sama fixture=live-one '
            'client=tv exact_provider_bytes=true exact_stream_join=false '
            'transport_verified=false complete=false native_streams=1 hash_correlations=0 '
            'blocking_stage=node_native_stream_hash_unmatched raw_address_retained=false',
            temporal_markers[0].replace('proof_authority=false','proof_authority=true'),
            temporal_markers[0].replace('in_player_frames=2','in_player_frames=1'),
            temporal_markers[0].replace('state=changing_visible_scene_candidate',
                                         'state=verified_decoded_media'),
            temporal_markers[0].replace('changed_fraction=0.', 'changed_fraction=NaN.'),
        ]) + '\n', encoding='utf8')
        brain_file = workspace / 'brain.json'
        env = dict(os.environ, NIAKVIO_BRAIN_NONBLOCKING='1')
        brain = subprocess.run(
            ['node', str(ROOT / 'engine_v2/scripts/diagnose-native-reader.mjs'),
             '--output', str(brain_file), str(marker_file)],
            cwd=ROOT, env=env, text=True, capture_output=True)
        assert brain.returncode == 0, brain.stderr
        result = json.loads(brain_file.read_text(encoding='utf8'))
        assert result['nativeVisualReuseSuspected'] == 1, result.get('nativeVisualReuseDiagnostics')
        assert result['nativeVisualReuseDiagnosticObserved'] == 1
        assert result['nativeVisualTemporalDiagnosticObserved'] == 9
        assert result['nativeVisualCrossCaptureDiagnosticObserved'] == 1
        assert len(result['nativeVisualCrossCaptureDiagnostics']) == 1
        cross=result['nativeVisualCrossCaptureDiagnostics'][0]
        assert cross['fixture'] == 'cross-visible'
        assert cross['state'] == 'cross_capture_visible_change_candidate'
        assert cross['changedFraction'] >= .15 and cross['meanDelta'] >= 8
        assert cross['proofAuthority'] is False
        assert cross['nativePlaybackAuthority'] is False
        assert cross['contentIdentityAuthority'] is False
        assert cross['providerJsMutationAllowed'] is False
        cross_debts=[item for item in result['nativeProofDebtTasks']
                     if item['fixture']=='cross-visible'
                     and item['kind']=='missing_media_identity_or_transport_proof']
        assert len(cross_debts) == 1, cross_debts
        assert cross_debts[0]['crossCaptureVisualState'] == 'cross_capture_visible_change_candidate'
        assert cross_debts[0]['blockedStage'] == 'stream_identity_unverified'
        assert cross_debts[0]['nextEvidenceTool'] == 'source_episode_identity_coordinate'
        assert cross_debts[0]['providerJsMutationAllowed'] is False
        temporal = [item for item in result['nativeVisualTemporalDiagnostics']
                    if item['fixture'] == 'live-one']
        assert len(temporal) == 1 and temporal[0]['inPlayerFrames'] == 2, temporal
        assert temporal[0]['temporalState'] == 'changing_visible_scene_candidate'
        assert temporal[0]['proofAuthority'] is False
        assert temporal[0]['providerJsMutationAllowed'] is False
        tasks = [item for item in result['nativeProofDebtTasks']
                 if item['fixture'] == 'live-one'
                 and item['kind'] == 'missing_media_identity_or_transport_proof']
        assert len(tasks) == 1
        assert tasks[0]['nextEvidenceTool'] == 'node_native_final_media_receipt'
        assert tasks[0]['temporalState'] == 'changing_visible_scene_candidate'
        assert tasks[0]['providerJsMutationAllowed'] is False
        row = result['nativeVisualReuseDiagnostics'][0]
        assert row['proofAuthority'] is False and row['providerJsMutationAllowed'] is False
        assert row['publicationAuthority'] is False
        assert result['policy']['visualReuseDiagnosticProviderMutationAllowed'] is False
        assert result['policy']['visualReuseDiagnosticProofAuthority'] is False
        print('NATIVE_VISUAL_BRAIN_TEST_OK suspected=1 provider_mutations=0')


if __name__ == '__main__':
    run()
