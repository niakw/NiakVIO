#!/usr/bin/env node
'use strict';

// Real corpus analyzer and production player gate must agree: READY and a
// plausible duration without nonzero video dimensions is not decoded media.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const root = path.resolve(__dirname, '..');
const fixture = 'jujutsu-kaisen-s01e01';
const collection = path.join(root, 'scripts/analyze_native_corpus_collection.cjs');
const player = path.join(root, 'scripts/gate_native_player_reached.cjs');
const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'niakvio-native-gate-'));

function run(extraPlayerFields, extraTransportFields = '') {
  const log = path.join(temp, 'native.log');
  fs.writeFileSync(log, [
    `FIELD_NATIVE_CORPUS_BEGIN client=tv fixture=${fixture} providers=1`,
    `FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=${fixture} provider64=RlJFTkNILU1BTkdB enabled=true logical_type=anime request_type=anime route_mode=declared`,
    `FIELD_NATIVE_RESULT client=tv fixture=${fixture} provider64=RlJFTkNILU1BTkdB request_type=anime route_mode=declared enabled=true duration_ms=12583 count=2`,
    `FIELD_NATIVE_TRANSPORT client=tv fixture=${fixture} provider64=RlJFTkNILU1BTkdB request_type=anime route_mode=declared index=0 state=ok kind=hls status=200 ${extraTransportFields}`,
    `FIELD_NATIVE_PLAYER client=tv fixture=${fixture} provider64=RlJFTkNILU1BTkdB request_type=anime route_mode=declared index=0 state=ready engine=nuvio-tv-production production_surface=true duration_seconds=1435.007 failure_stage=none ${extraPlayerFields}`,
    `FIELD_NATIVE_CORPUS_END client=tv fixture=${fixture} errors=0`,
    '',
  ].join('\n'), 'utf8');

  const observed = spawnSync(process.execPath, [collection, fixture, log], {
    cwd: root, encoding: 'utf8', timeout: 30000,
  });
  const authoritative = spawnSync(process.execPath, [player, log], {
    cwd: root, encoding: 'utf8', timeout: 30000,
    env: { ...process.env, NIAKVIO_NATIVE_PLAYER_GATE_BLOCKING: '1' },
  });
  assert.equal(observed.error, undefined, observed.stderr);
  assert.equal(authoritative.error, undefined, authoritative.stderr);
  return {
    observed,
    authoritative,
    collectionOutput: observed.stdout + observed.stderr,
    playerOutput: authoritative.stdout + authoritative.stderr,
  };
}

try {
  const undecoded = run('video_width=0 video_height=0 audio_track_count=0');
  assert.match(undecoded.collectionOutput, /player_terminals=1 media_verified=0/);
  assert.match(undecoded.collectionOutput, /zero_media_verified:tv:jujutsu-kaisen-s01e01/);
  assert.notEqual(undecoded.observed.status, 0);
  assert.match(undecoded.playerOutput, /playback_verified=0/);
  assert.notEqual(undecoded.authoritative.status, 0);

  // An app which loaded/ran a provider but got zero streams is not an
  // infrastructure outage. Keep failure blocking and label absent proof
  // separately so Repair doesn't chase the wrong layer.
  const zeroLog = path.join(temp, 'zero-streams.log');
  fs.writeFileSync(zeroLog, [
    `FIELD_NATIVE_CORPUS_BEGIN client=tv fixture=${fixture} providers=1`,
    `FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=${fixture} provider64=QU5JS09UT1RW enabled=true logical_type=anime request_type=anime route_mode=declared`,
    `FIELD_NATIVE_RESULT client=tv fixture=${fixture} provider64=QU5JS09UT1RW request_type=anime route_mode=declared enabled=true duration_ms=2025 count=0`,
    `FIELD_NATIVE_CORPUS_END client=tv fixture=${fixture} errors=0`,
    '',
  ].join('\\n'), 'utf8');
  const zero = spawnSync(process.execPath, [collection, fixture, zeroLog], {
    cwd: root, encoding: 'utf8', timeout: 30000,
  });
  assert.equal(zero.error, undefined, zero.stderr);
  assert.notEqual(zero.status, 0, 'zero streams cannot be accepted as playback');
  assert.match(zero.stdout, /FIELD_NATIVE_CORPUS_PROOF_MISSING zero_positive_provider_results:tv:/);
  assert.match(zero.stdout, /FIELD_NATIVE_CORPUS_PROOF_MISSING zero_player_terminals:tv:/);
  assert.match(zero.stdout, /FIELD_NATIVE_CORPUS_PROOF_MISSING zero_media_verified:tv:/);
  assert.doesNotMatch(zero.stdout, /FIELD_NATIVE_CORPUS_INFRA_ERROR zero_positive_provider_results/);

  // Genuine missing traversal markers remain infrastructure diagnostics.
  fs.writeFileSync(zeroLog, `FIELD_NATIVE_CORPUS_BEGIN client=tv fixture=${fixture} providers=1\\n`, 'utf8');
  const truncated = spawnSync(process.execPath, [collection, fixture, zeroLog], {
    cwd: root, encoding: 'utf8', timeout: 30000,
  });
  assert.notEqual(truncated.status, 0);
  assert.match(truncated.stdout, /FIELD_NATIVE_CORPUS_INFRA_ERROR missing_end:tv:/);
  assert.match(truncated.stdout, /FIELD_NATIVE_CORPUS_INFRA_ERROR zero_provider_executions:tv:/);

  const decodedFormat = run('video_width=1280 video_height=720 audio_track_count=1');
  assert.match(decodedFormat.collectionOutput, /player_terminals=1 media_verified=1/);
  assert.equal(decodedFormat.observed.status, 0, decodedFormat.collectionOutput);
  assert.match(decodedFormat.playerOutput, /playback_verified=1/);
  assert.equal(decodedFormat.authoritative.status, 0, decodedFormat.playerOutput);

  // v35 regression: the HLS transport advertises FR+EN plus one integrated FR
  // subtitle while the TV observer extracts zero audio rows after the production
  // Audio control was found. Keep media fail-closed, but attribute this exact
  // contradiction to the Compose observer layer rather than provider/Media3.
  const collapsedTracks = run(
    'video_width=1280 video_height=720 audio_track_count=0 audio_track_languages64=AA subtitle_track_count=-1 subtitle_track_languages64=AA',
    'audio_track_count=2 audio_track_languages64=ZnIsZW4 subtitle_track_count=1 subtitle_track_languages64=ZnI',
  );
  assert.match(collapsedTracks.collectionOutput, /media_verified=0/);
  assert.match(collapsedTracks.collectionOutput, /playback_audio_ui_observer_empty/);
  assert.notEqual(collapsedTracks.observed.status, 0);
  assert.match(collapsedTracks.playerOutput, /failure_class=playback_audio_ui_observer_empty/);
  assert.match(collapsedTracks.playerOutput, /playback_verified=0/);
  assert.notEqual(collapsedTracks.authoritative.status, 0);

  const preservedTracks = run(
    'video_width=1280 video_height=720 audio_track_count=2 audio_track_languages64=ZnIsZW4 subtitle_track_count=1 subtitle_track_languages64=ZnI',
    'audio_track_count=2 audio_track_languages64=ZnIsZW4 subtitle_track_count=1 subtitle_track_languages64=ZnI',
  );
  assert.match(preservedTracks.collectionOutput, /media_verified=1/);
  assert.equal(preservedTracks.observed.status, 0, preservedTracks.collectionOutput);
  assert.match(preservedTracks.playerOutput, /playback_verified=1/);
  assert.equal(preservedTracks.authoritative.status, 0, preservedTracks.playerOutput);

  // A valid video format with an explicit playback error is not media proof.
  const failed = run('video_width=1280 video_height=720 audio_track_count=1 failure_stage=media_source');
  assert.match(failed.collectionOutput, /media_verified=0/);
  assert.match(failed.playerOutput, /playback_verified=0/);
} finally {
  fs.rmSync(temp, { recursive: true, force: true });
}
console.log('Native collection video/track topology gate agrees with production player gate');
