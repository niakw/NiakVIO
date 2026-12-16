#!/usr/bin/env python3
"""Strict media controls must reject short, refused or incomplete endpoints."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('cross_provider', ROOT / 'scripts/check_cross_provider_playback.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def good(kind='mp4'):
    return {'host': 'media.example.com', 'http_status': 206, 'kind': kind, 'bytes_sampled': 32768,
            'playback_verified': True, 'payload_verified': True, 'direct_signature_verified': True,
            'variant_reachable': True, 'segment_reachable': True,
            'audio_manifest_reachable': None, 'audio_segment_reachable': None,
            'content_identity_status': 'match', 'content_identity_reason': 'matching_catalogue_id',
            'media_duration_seconds': 1440, 'expected_duration_seconds': 1440,
            'duration_identity_authoritative': True, 'duration_identity_mismatch': False,
            'short_vod_preview': False,
            'media_decode': {'attempted': True, 'outcome': 'decoded', 'framesDecoded': 1}}


class CrossProviderTests(unittest.TestCase):
    def test_real_media_contract_and_boundaries(self):
        for kind in ('mp4', 'matroska', 'hls'):
            self.assertTrue(mod.public_probe(good(kind))['passedMediaControl'])
        for duration in (792, 2592):
            self.assertTrue(mod.public_probe({**good(), 'media_duration_seconds': duration})['passedMediaControl'])
        failures = [{'media_duration_seconds': value} for value in (5, 0, None, True, float('nan'), 791, 2593)]
        failures += [{'http_status': 403}, {'kind': 'dash'}, {'kind': 'mpegts'},
                     {'content_identity_status': 'unknown'}, {'content_identity_status': 'contradiction'},
                     {'direct_signature_verified': False}, {'bytes_sampled': 0},
                     {'expected_duration_seconds': 5}, {'duration_identity_authoritative': False},
                     {'duration_identity_mismatch': True}, {'short_vod_preview': True},
                     {'playback_verified': 1}, {'payload_verified': False}]
        failures += [{'media_decode': value} for value in (None, {},
            {'attempted': True, 'outcome': 'failed', 'framesDecoded': 0},
            {'attempted': False, 'outcome': 'decoded', 'framesDecoded': 1},
            {'attempted': True, 'outcome': 'decoded', 'framesDecoded': True})]
        for changed in failures:
            with self.subTest(changed=changed):
                self.assertFalse(mod.public_probe({**good(), **changed})['passedMediaControl'])
        duration_only = mod.public_probe({**good(), 'content_identity_reason': 'fixture_duration_match'})
        self.assertFalse(duration_only['passedMediaControl'])
        self.assertEqual(duration_only['identityBasis'], 'unverified')

        source_coordinate = mod.public_probe({
            **good(),
            'content_identity_reason': 'provider_source_coordinate',
        })
        self.assertFalse(source_coordinate['passedMediaControl'])
        self.assertEqual(source_coordinate['content_identity_reason'], 'provider_source_coordinate')
        self.assertEqual(source_coordinate['identityBasis'], 'unverified')
        for mismatch in (
            'provider_source_coordinate_mismatch',
            'provider_source_title_mismatch',
            'provider_source_identity_incomplete',
        ):
            projected = mod.public_probe({
                **good(),
                'content_identity_status': 'contradiction',
                'content_identity_reason': mismatch,
            })
            self.assertEqual(projected['content_identity_reason'], mismatch)
            self.assertFalse(projected['passedMediaControl'])

    def test_hls_requires_variant_and_segment_and_no_failed_audio(self):
        for field in ('variant_reachable', 'segment_reachable'):
            for value in (False, None, 1):
                self.assertFalse(mod.public_probe({**good('hls'), field: value})['passedMediaControl'])
        for field in ('audio_manifest_reachable', 'audio_segment_reachable'):
            self.assertFalse(mod.public_probe({**good('hls'), field: False})['passedMediaControl'])

    def test_report_distinguishes_execution_from_media_and_hides_private_fields(self):
        tests = []
        for fixture in mod.FIXTURES:
            tests.append({'fixture': {'tmdbId': fixture, 'season': 1, 'episode': 1},
                          'streams_returned': 4, 'streams_playable': 4, 'streams_probed': 1,
                          'host_results': [{**good(), 'http_status': 403,
                              'url': 'PRIVATE_URL', 'headers': {'Cookie': 'PRIVATE_COOKIE'},
                              'body': 'PRIVATE_BODY', 'category': 'PRIVATE_CATEGORY',
                              'content_identity_reason': 'PRIVATE_REASON'}]})
        report = mod.public_report('anime-sama', 'a' * 40, 'b' * 64, {'tests': tests, 'private': 'PRIVATE'})
        self.assertTrue(report['executionSucceeded'])
        self.assertFalse(report['passedMediaControl'])
        self.assertFalse(any(row['passedMediaControl'] for row in report['fixtures']))
        self.assertNotIn('PRIVATE', json.dumps(report))
        tests[0]['host_results'] = [good()]
        report = mod.public_report('anime-sama', 'a' * 40, 'b' * 64, {'tests': tests})
        self.assertTrue(report['fixtures'][0]['passedMediaControl'])
        self.assertFalse(report['fixtures'][1]['passedMediaControl'])
        tests[0]['streams_returned'] = 0
        report = mod.public_report('anime-sama', 'a' * 40, 'b' * 64, {'tests': tests})
        self.assertFalse(report['fixtures'][0]['passedMediaControl'])
        self.assertRaises(ValueError, mod.public_report, 'anime-sama', 'a' * 40, 'b' * 64, {'tests': tests[:1]})

    def test_zero_stream_evidence_retains_short_media_and_refusal_without_inputs(self):
        events = [{'host': 'site.example.com', 'stage': 'search', 'status': 200}] * 30
        events += [{'host': 'media.example.com', 'stage': 'media', 'status': 206,
                    'url': 'PRIVATE_URL', 'headers': {'Cookie': 'PRIVATE_COOKIE'},
                    'media_observation': {'signature': 'mp4', 'durationSeconds': 5,
                        'bytesSampled': 32768, 'readState': 'data', 'cancelState': 'complete',
                        'body': 'PRIVATE_BODY'}},
                   {'host': 'reader.example.com', 'stage': 'player', 'status': 403, 'body': 'PRIVATE_BODY'}]
        projected = mod.network_evidence(events)
        self.assertEqual(len(projected), 24)
        self.assertEqual(projected[0]['mediaObservation']['durationSeconds'], 5)
        self.assertEqual(projected[1]['status'], 403)
        self.assertNotIn('PRIVATE', json.dumps(projected))

    def test_fixed_comparison_config_without_rotation_or_fallback(self):
        original = mod.verifier.load(ROOT / 'health-config.json')
        before = copy.deepcopy(original)
        config = mod.comparison_config(original)
        self.assertEqual(original, before)
        self.assertEqual([str(row['tmdbId']) for row in config['fixtures']['anime']], list(mod.FIXTURES))
        self.assertEqual(config['fixtures']['movie'], [])
        mode = config['modes']['deep']
        self.assertEqual(mode['primary_fixture_limit_per_category'], 2)
        self.assertEqual(mode['fallback_fixture_limit_per_category'], 0)
        self.assertFalse(mode['probe_streams_adaptively'])
        self.assertEqual(mode['max_streams_to_probe'], 3)
        self.assertEqual(mode['provider_timeout_ms'], 70000)
        self.assertEqual(mode['stream_probe_timeout_ms'], 18000)

    def test_staged_bytes_match_registry_and_current_published_projection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); stage = root / 'stage'; providers = root / 'providers'; vf = root / 'vf'
            stage.mkdir(); providers.mkdir(); vf.mkdir()
            data = b'published provider bytes'; digest = hashlib.sha256(data).hexdigest()
            filename = 'providers/anime-sama-' + digest[:16] + '.js'
            (root / filename).write_bytes(data); (stage / 'provider.js').write_bytes(data)
            (root / 'manifest.json').write_text(json.dumps({'scrapers': [
                {'id': 'ANIME-SAMA', 'enabled': True, 'filename': filename}]}))
            (vf / 'manifest.json').write_text(json.dumps({'scrapers': []}))
            (stage / 'candidates.json').write_text(json.dumps({'candidates': [
                {'canonical_id': 'anime-sama', 'local_path': 'provider.js', 'sha256': digest}]}))
            self.assertEqual(mod.staged_hash('anime-sama', stage, root), digest)
            (stage / 'provider.js').write_bytes(b'mutated')
            self.assertRaises(ValueError, mod.staged_hash, 'anime-sama', stage, root)

    def test_staged_bytes_accept_strict_france_only_projection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); stage = root / 'stage'; providers = root / 'providers'; vf = root / 'vf'
            stage.mkdir(); providers.mkdir(); vf.mkdir()
            data = b'france only published provider bytes'; digest = hashlib.sha256(data).hexdigest()
            filename = 'providers/frenchstream-' + digest[:16] + '.js'
            (root / filename).write_bytes(data); (stage / 'provider.js').write_bytes(data)
            (root / 'manifest.json').write_text(json.dumps({'scrapers': []}))
            (vf / 'manifest.json').write_text(json.dumps({'scrapers': [
                {'id': 'FRENCHSTREAM', 'enabled': True, 'filename': '../' + filename}]}))
            (stage / 'candidates.json').write_text(json.dumps({'candidates': [
                {'canonical_id': 'frenchstream', 'local_path': 'provider.js', 'sha256': digest}]}))
            self.assertEqual(mod.staged_hash('frenchstream', stage, root), digest)


if __name__ == '__main__':
    unittest.main()
