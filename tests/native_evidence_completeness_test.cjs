'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { assessNativeEvidence } = require('../scripts/native_evidence_completeness.cjs');

function writeLog(dir, name, lines) {
  const file = path.join(dir, name);
  fs.writeFileSync(file, `${lines.join('\n')}\n`);
  return file;
}

function baseEvidence(routeLines, frontendLines) {
  return [
    'FIELD_NATIVE_CORPUS_BEGIN client=tv fixture=sinners-2025 providers=1',
    'FIELD_NATIVE_EVIDENCE_INSTRUMENTED client=tv',
    'FIELD_NATIVE_REPOSITORY_LOAD_BEGIN client=tv fixture=sinners-2025 expected=1',
    'FIELD_NATIVE_REPOSITORY_CACHE_HIT client=tv fixture=sinners-2025',
    'FIELD_NATIVE_REPOSITORY_LOAD_RESULT client=tv fixture=sinners-2025',
    'FIELD_NATIVE_PROVIDER_LOAD_RESULT client=tv fixture=sinners-2025 provider=test',
    ...routeLines,
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=ui-launched',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=corpus-begin',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=repository-load',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=repository-loaded',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-load-state',
    ...frontendLines,
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=corpus-end',
    'FIELD_NATIVE_CORPUS_END client=tv fixture=sinners-2025',
  ];
}

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'niakvio-native-evidence-'));
try {
  const skippedOnly = writeLog(tmp, 'skipped-only.log', baseEvidence([
    'FIELD_NATIVE_PROVIDER_SKIPPED client=tv fixture=sinners-2025 provider=test reason=unsupported_type',
  ], []));
  const skippedAssessment = assessNativeEvidence([skippedOnly]);
  assert.equal(skippedAssessment.complete, false, 'skipped-only corpus must never be complete');
  assert.ok(
    skippedAssessment.problems.includes('missing_provider_execution:tv:sinners-2025'),
    `missing execution problem not reported: ${JSON.stringify(skippedAssessment.problems)}`,
  );
  assert.equal(skippedAssessment.stats.providerExecutions, 0);

  const executedNoPlayer = writeLog(tmp, 'executed-no-player.log', baseEvidence([
    'FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie',
    'FIELD_NATIVE_RESULT client=tv fixture=sinners-2025 provider=test request_type=movie returned=0',
  ], [
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-loading',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-result',
  ]));
  const executedAssessment = assessNativeEvidence([executedNoPlayer]);
  assert.equal(
    executedAssessment.complete,
    true,
    `real provider execution with zero returned streams remains valid evidence: ${JSON.stringify(executedAssessment.problems)}`,
  );
  assert.equal(executedAssessment.stats.providerExecutions, 1);
  assert.equal(executedAssessment.stats.playerProbes, 0);

  const collapsedMultiAudio = writeLog(tmp, 'multi-audio-collapsed.log', baseEvidence([
    'FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie',
    'FIELD_NATIVE_RESULT client=tv fixture=sinners-2025 provider=test request_type=movie returned=1',
    'FIELD_NATIVE_PLAYER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie index=0',
    'FIELD_NATIVE_PLAYER client=tv fixture=sinners-2025 provider=test request_type=movie index=0 state=ready audio_track_count=1',
    'FIELD_NATIVE_TRANSPORT client=tv fixture=sinners-2025 provider=test request_type=movie index=0 state=ok kind=hls audio_track_count=2',
  ], [
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-loading',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-result',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=player-start',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=player-result',
  ]));
  const collapsedAssessment = assessNativeEvidence([collapsedMultiAudio]);
  assert.equal(collapsedAssessment.complete, false, 'multi-audio master collapsed to one player track must fail');
  assert.ok(
    collapsedAssessment.problems.some((row) => row.startsWith('multi_audio_player_collapsed:tv:sinners-2025:test:movie:0:')),
    `missing multi-audio collapse problem: ${JSON.stringify(collapsedAssessment.problems)}`,
  );
  assert.equal(collapsedAssessment.stats.multiAudioExpected, 1);
  assert.equal(collapsedAssessment.stats.multiAudioVerified, 0);

  const emptyTvObserver = writeLog(tmp, 'tv-track-observer-empty.log', baseEvidence([
    'FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie',
    'FIELD_NATIVE_RESULT client=tv fixture=sinners-2025 provider=test request_type=movie returned=1',
    'FIELD_NATIVE_PLAYER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie index=0',
    'FIELD_NATIVE_PLAYER client=tv fixture=sinners-2025 provider=test request_type=movie index=0 state=ready video_height=720 audio_track_count=0 subtitle_track_count=0',
    'FIELD_NATIVE_TRANSPORT client=tv fixture=sinners-2025 provider=test request_type=movie index=0 state=ok kind=hls audio_track_count=2 audio_track_languages64=ZnIsZW4 subtitle_track_count=1 subtitle_track_languages64=ZnI',
  ], [
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-loading',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-result',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=player-start',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=player-result',
  ]));
  const emptyTvObserverAssessment = assessNativeEvidence([emptyTvObserver]);
  assert.equal(emptyTvObserverAssessment.complete, false);
  assert.ok(emptyTvObserverAssessment.problems.some((row) =>
    row.startsWith('multi_audio_player_ui_observation_empty:tv:sinners-2025:test:movie:0:')));
  assert.ok(emptyTvObserverAssessment.problems.some((row) =>
    row.startsWith('integrated_subtitle_ui_observation_empty:tv:sinners-2025:test:movie:0:')));
  assert.ok(!emptyTvObserverAssessment.problems.some((row) =>
    row.startsWith('multi_audio_player_collapsed:tv:sinners-2025:test:movie:0:')));
  assert.ok(!emptyTvObserverAssessment.problems.some((row) =>
    row.startsWith('integrated_subtitle_player_collapsed:tv:sinners-2025:test:movie:0:')));

  const languageCollapsedMultiAudio = writeLog(tmp, 'multi-audio-language-collapsed.log', baseEvidence([
    'FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie',
    'FIELD_NATIVE_RESULT client=tv fixture=sinners-2025 provider=test request_type=movie returned=1',
    'FIELD_NATIVE_PLAYER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie index=0',
    'FIELD_NATIVE_PLAYER client=tv fixture=sinners-2025 provider=test request_type=movie index=0 state=ready audio_track_count=2 audio_track_languages64=ZW4',
    'FIELD_NATIVE_TRANSPORT client=tv fixture=sinners-2025 provider=test request_type=movie index=0 state=ok kind=hls audio_track_count=2 audio_track_languages64=ZW4sZnI',
  ], [
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-loading',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-result',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=player-start',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=player-result',
  ]));
  const languageCollapsedAssessment = assessNativeEvidence([languageCollapsedMultiAudio]);
  assert.equal(languageCollapsedAssessment.complete, false, 'matching track counts with a missing language must fail');
  assert.ok(
    languageCollapsedAssessment.problems.some((row) => row.startsWith('multi_audio_language_observation_missing:tv:sinners-2025:test:movie:0:')),
    `missing multi-audio language collapse problem: ${JSON.stringify(languageCollapsedAssessment.problems)}`,
  );
  assert.equal(languageCollapsedAssessment.stats.multiAudioExpected, 1);
  assert.equal(languageCollapsedAssessment.stats.multiAudioVerified, 1);
  assert.equal(languageCollapsedAssessment.stats.multiAudioLanguageExpected, 1);
  assert.equal(languageCollapsedAssessment.stats.multiAudioLanguageVerified, 0);

  const preservedMultiAudio = writeLog(tmp, 'multi-audio-preserved.log', baseEvidence([
    'FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie',
    'FIELD_NATIVE_RESULT client=tv fixture=sinners-2025 provider=test request_type=movie returned=1',
    'FIELD_NATIVE_PLAYER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie index=0',
    'FIELD_NATIVE_PLAYER client=tv fixture=sinners-2025 provider=test request_type=movie index=0 state=ready audio_track_count=2',
    'FIELD_NATIVE_TRANSPORT client=tv fixture=sinners-2025 provider=test request_type=movie index=0 state=ok kind=hls audio_track_count=2',
  ], [
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-loading',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-result',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=player-start',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=player-result',
  ]));
  const preservedAssessment = assessNativeEvidence([preservedMultiAudio]);
  assert.equal(
    preservedAssessment.complete,
    true,
    `two-track master must remain multi-audio in production player: ${JSON.stringify(preservedAssessment.problems)}`,
  );
  assert.equal(preservedAssessment.stats.multiAudioExpected, 1);
  assert.equal(preservedAssessment.stats.multiAudioVerified, 1);

  const variantLowCoherent = writeLog(tmp, 'variant-low-coherent.log', baseEvidence([
    'FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie',
    'FIELD_NATIVE_RESULT client=tv fixture=sinners-2025 provider=test request_type=movie returned=1',
    'FIELD_NATIVE_PLAYER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie index=0',
    'FIELD_NATIVE_PLAYER client=tv fixture=sinners-2025 provider=test request_type=movie index=0 state=ready advertised_quality64=QWRhcHRpdmU video_height=540 audio_track_count=1 audio_track_languages64=aGk subtitle_track_count=1 subtitle_track_languages64=ZnI',
    'FIELD_NATIVE_TRANSPORT client=tv fixture=sinners-2025 provider=test request_type=movie index=0 state=ok kind=hls audio_track_count=4 audio_track_languages64=aGksZW4sZnIsZXM subtitle_track_count=2 subtitle_track_languages64=ZnIsZW4 audio_variant_matrix64=NTQwOmhpOzcyMDpoaXxlbnxmcnxlcw subtitle_variant_matrix64=NTQwOmZyOzcyMDpmcnxlbg',
  ], [
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-loading',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-result',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=player-start',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=player-result',
  ]));
  const variantLowAssessment = assessNativeEvidence([variantLowCoherent]);
  assert.equal(variantLowAssessment.complete, true, JSON.stringify(variantLowAssessment.problems));

  const variantHighCollapsed = writeLog(tmp, 'variant-high-collapsed.log', baseEvidence([
    'FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie',
    'FIELD_NATIVE_RESULT client=tv fixture=sinners-2025 provider=test request_type=movie returned=1',
    'FIELD_NATIVE_PLAYER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie index=0',
    'FIELD_NATIVE_PLAYER client=tv fixture=sinners-2025 provider=test request_type=movie index=0 state=ready advertised_quality64=QWRhcHRpdmU video_height=720 audio_track_count=1 audio_track_languages64=aGk subtitle_track_count=1 subtitle_track_languages64=ZnI',
    'FIELD_NATIVE_TRANSPORT client=tv fixture=sinners-2025 provider=test request_type=movie index=0 state=ok kind=hls audio_track_count=4 audio_track_languages64=aGksZW4sZnIsZXM subtitle_track_count=2 subtitle_track_languages64=ZnIsZW4 audio_variant_matrix64=NTQwOmhpOzcyMDpoaXxlbnxmcnxlcw subtitle_variant_matrix64=NTQwOmZyOzcyMDpmcnxlbg',
  ], [
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-loading',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-result',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=player-start',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=player-result',
  ]));
  const variantHighAssessment = assessNativeEvidence([variantHighCollapsed]);
  assert.equal(variantHighAssessment.complete, false);
  assert.ok(variantHighAssessment.problems.some((row) => row.startsWith('multi_audio_player_collapsed:')));
  assert.ok(variantHighAssessment.problems.some((row) => row.startsWith('integrated_subtitle_player_collapsed:')));

  const fixed4kMismatch = writeLog(tmp, 'fixed-4k-mismatch.log', baseEvidence([
    'FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie',
    'FIELD_NATIVE_RESULT client=tv fixture=sinners-2025 provider=test request_type=movie returned=1',
    'FIELD_NATIVE_PLAYER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie index=0',
    'FIELD_NATIVE_PLAYER client=tv fixture=sinners-2025 provider=test request_type=movie index=0 state=ready advertised_quality64=MjE2MHA video_height=720 audio_track_count=1 subtitle_track_count=0',
    'FIELD_NATIVE_TRANSPORT client=tv fixture=sinners-2025 provider=test request_type=movie index=0 state=ok kind=hls audio_track_count=1 subtitle_track_count=0',
  ], [
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-loading',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-result',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=player-start',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=player-result',
  ]));
  const fixed4kAssessment = assessNativeEvidence([fixed4kMismatch]);
  assert.equal(fixed4kAssessment.complete, false);
  assert.ok(fixed4kAssessment.problems.some((row) => row.startsWith('fixed_quality_player_mismatch:')));

  const adaptive720 = writeLog(tmp, 'adaptive-720.log', baseEvidence([
    'FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie',
    'FIELD_NATIVE_RESULT client=tv fixture=sinners-2025 provider=test request_type=movie returned=1',
    'FIELD_NATIVE_PLAYER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie index=0',
    'FIELD_NATIVE_PLAYER client=tv fixture=sinners-2025 provider=test request_type=movie index=0 state=ready advertised_quality64=QWRhcHRpdmU video_height=720 audio_track_count=1 subtitle_track_count=0',
    'FIELD_NATIVE_TRANSPORT client=tv fixture=sinners-2025 provider=test request_type=movie index=0 state=ok kind=hls audio_track_count=1 subtitle_track_count=0',
  ], [
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-loading',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=provider-result',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=player-start',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=player-result',
  ]));
  const adaptiveAssessment = assessNativeEvidence([adaptive720]);
  assert.equal(adaptiveAssessment.complete, true, JSON.stringify(adaptiveAssessment.problems));


  // A later route must not overwrite earlier player/transport evidence.
  const routePhases = ['provider-loading', 'provider-result', 'player-start', 'player-result']
    .map(phase => `FIELD_NATIVE_FRONTEND_CAPTURE client=tv fixture=sinners-2025 phase=${phase}`);
  const routeRecords = (type, observed, expected, subtitleLang = 'ZnI') => {
    const key = `client=tv fixture=sinners-2025 provider=test request_type=${type}`;
    return [
      `FIELD_NATIVE_PROVIDER_BEGIN ${key}`,
      `FIELD_NATIVE_RESULT ${key} returned=1`,
      `FIELD_NATIVE_PLAYER_BEGIN ${key} index=0`,
      `FIELD_NATIVE_PLAYER ${key} index=0 state=ready audio_track_count=${observed} subtitle_track_count=1 subtitle_track_languages64=${subtitleLang}`,
      `FIELD_NATIVE_TRANSPORT ${key} index=0 state=ok kind=hls audio_track_count=${expected} subtitle_track_count=1 subtitle_track_languages64=ZnI`,
    ];
  };
  for (const [name, records] of [
    ['route-collision-forward', [...routeRecords('movie', 1, 2), ...routeRecords('tv', 1, 1)]],
    ['route-collision-reverse', [...routeRecords('tv', 1, 1), ...routeRecords('movie', 1, 2)]],
  ]) {
    const result = assessNativeEvidence([writeLog(tmp, name, baseEvidence(records, routePhases))]);
    assert.equal(result.complete, false, name);
    assert.ok(result.problems.some(row => row.startsWith('multi_audio_player_collapsed:tv:sinners-2025:test:movie:0:')), name);
    assert.equal(result.stats.multiAudioExpected, 1);
    assert.equal(result.stats.multiAudioVerified, 0);
  }
  const bothValid = assessNativeEvidence([writeLog(tmp, 'both-routes-valid', baseEvidence([
    ...routeRecords('movie', 2, 2), ...routeRecords('tv', 2, 2),
  ], routePhases))]);
  assert.equal(bothValid.complete, true, JSON.stringify(bothValid.problems));
  assert.equal(bothValid.stats.multiAudioVerified, 2);
  assert.equal(bothValid.stats.integratedSubtitleVerified, 2);
  const missingTransportType = routeRecords('movie', 2, 2).map(row =>
    row.startsWith('FIELD_NATIVE_TRANSPORT ') ? row.replace(' request_type=movie', '') : row);
  const missingType = assessNativeEvidence([writeLog(tmp, 'missing-transport-type', baseEvidence(missingTransportType, routePhases))]);
  assert.equal(missingType.complete, false);
  assert.ok(missingType.problems.includes('invalid_request_type:transport:tv:sinners-2025:test:<missing>'));
  const missingLanguage = assessNativeEvidence([writeLog(tmp, 'missing-subtitle-language', baseEvidence(
    routeRecords('movie', 2, 2, '').map(row => row.replace(' subtitle_track_languages64= ', ' ')), routePhases))]);
  assert.equal(missingLanguage.complete, false);
  assert.ok(missingLanguage.problems.some(row => row.startsWith('integrated_subtitle_language_observation_missing:tv:sinners-2025:test:movie:0:')));
  assert.equal(missingLanguage.stats.integratedSubtitleVerified, 0);


  const frontendScope = (client, fixture) => baseEvidence([
    'FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=sinners-2025 provider=test request_type=movie',
    'FIELD_NATIVE_RESULT client=tv fixture=sinners-2025 provider=test request_type=movie returned=0',
  ], routePhases.slice(0, 2)).map(row => row.replaceAll('client=tv', `client=${client}`).replaceAll('fixture=sinners-2025', `fixture=${fixture}`));
  const noFrontend = rows => rows.filter(row => !row.startsWith('FIELD_NATIVE_FRONTEND_CAPTURE '));
  const unscopedFrontend = rows => rows.map(row => row.startsWith('FIELD_NATIVE_FRONTEND_CAPTURE ') ? row.replace(/ fixture=[^ ]+/, '') : row);
  const scopeA = frontendScope('tv', 'fixture-a');
  const scopeB = frontendScope('tv', 'fixture-b');
  const scopeDesktop = frontendScope('desktop', 'fixture-a');
  const missingScopeCapture = assessNativeEvidence([writeLog(tmp, 'scope-capture-missing', [...scopeA, ...noFrontend(scopeB)])]);
  assert.equal(missingScopeCapture.complete, false, 'capture from another fixture must not prove this fixture');
  assert.ok(missingScopeCapture.problems.includes('missing_frontend_phase:tv:fixture-b:provider-result'));
  const crossClientCapture = assessNativeEvidence([writeLog(tmp, 'cross-client-capture', [...scopeA, ...noFrontend(scopeDesktop)])]);
  assert.equal(crossClientCapture.complete, false);
  assert.ok(crossClientCapture.problems.includes('missing_frontend_phase:desktop:fixture-a:provider-result'));
  const explicitScopes = assessNativeEvidence([writeLog(tmp, 'explicit-scopes', [...scopeA, ...scopeB])]);
  assert.equal(explicitScopes.complete, true, JSON.stringify(explicitScopes.problems));
  const legacySingle = assessNativeEvidence([writeLog(tmp, 'legacy-single-scope', unscopedFrontend(scopeA))]);
  assert.equal(legacySingle.complete, true, JSON.stringify(legacySingle.problems));
  const legacyAmbiguous = assessNativeEvidence([writeLog(tmp, 'legacy-ambiguous-scopes', [...unscopedFrontend(scopeA), ...unscopedFrontend(scopeB)])]);
  assert.equal(legacyAmbiguous.complete, false);
  assert.ok(legacyAmbiguous.problems.includes('missing_frontend_phase:tv:fixture-a:provider-result'));
  assert.ok(legacyAmbiguous.problems.includes('missing_frontend_phase:tv:fixture-b:provider-result'));
  const legacyDifferentClients = assessNativeEvidence([writeLog(tmp, 'legacy-different-clients', [...unscopedFrontend(scopeA), ...unscopedFrontend(scopeDesktop)])]);
  assert.equal(legacyDifferentClients.complete, true, JSON.stringify(legacyDifferentClients.problems));


  // Invalid counters and missing indices cannot silently become valid zeroes.
  for (const malformed of ['NaN', 'Infinity', '-1', '1.5', '0x1', '9007199254740993', '0']) {
    const rows = frontendScope('tv', 'numeric-fixture').map(row =>
      row.startsWith('FIELD_NATIVE_CORPUS_BEGIN ') ? row.replace('providers=1', `providers=${malformed}`) : row);
    const result = assessNativeEvidence([writeLog(tmp, 'invalid-provider-count-' + malformed, rows)]);
    assert.equal(result.complete, false, malformed);
    assert.ok(result.problems.includes('invalid_corpus_provider_count:tv:numeric-fixture'), malformed);
  }
  const badRepoCount = assessNativeEvidence([writeLog(tmp, 'invalid-repository-count',
    frontendScope('tv', 'numeric-fixture').map(row => row.startsWith('FIELD_NATIVE_REPOSITORY_LOAD_BEGIN ') ? row.replace('expected=1', 'expected=NaN') : row))]);
  assert.equal(badRepoCount.complete, false);
  assert.ok(badRepoCount.problems.includes('invalid_repository_provider_count:tv:numeric-fixture'));

  for (const malformed of ['', '-1', '1.5', 'NaN', '0x0']) {
    const records = routeRecords('movie', 2, 2).map(row =>
      row.replace(' index=0', malformed ? ` index=${malformed}` : ''));
    const result = assessNativeEvidence([writeLog(tmp, 'invalid-stream-index-' + malformed, baseEvidence(records, routePhases))]);
    assert.equal(result.complete, false, malformed || 'missing');
    for (const kind of ['player_begin', 'player_result', 'transport']) {
      assert.ok(result.problems.includes(`invalid_stream_index:${kind}:tv:sinners-2025:test`));
    }
  }
  const languageOnly = routeRecords('movie', 2, 2).map(row =>
    row.startsWith('FIELD_NATIVE_PLAYER ') ? row.replace(' subtitle_track_count=1 subtitle_track_languages64=ZnI', '') :
      row.startsWith('FIELD_NATIVE_TRANSPORT ') ? row.replace(' audio_track_count=2 subtitle_track_count=1', '') : row);
  const languageOnlyResult = assessNativeEvidence([writeLog(tmp, 'language-only-transport', baseEvidence(languageOnly, routePhases))]);
  assert.equal(languageOnlyResult.complete, false);
  assert.ok(languageOnlyResult.problems.some(row => row.startsWith('integrated_subtitle_player_observation_missing:')));


  // Deduplicated language lists must not hide missing same-language renditions.
  const sameLanguageRecords = (audio, subtitles, audioLanguage = 'ZnI') =>
    routeRecords('movie', audio, 2).map(row =>
      row.startsWith('FIELD_NATIVE_PLAYER ')
        ? row.replace(' subtitle_track_count=1', ` audio_track_languages64=${audioLanguage} subtitle_track_count=${subtitles}`)
        : row.startsWith('FIELD_NATIVE_TRANSPORT ')
          ? row.replace(' subtitle_track_count=1', ' audio_track_languages64=ZnI subtitle_track_count=2')
          : row);
  const sameLanguageCollapsed = assessNativeEvidence([writeLog(tmp, 'same-language-collapsed',
    baseEvidence(sameLanguageRecords(1, 1), routePhases))]);
  assert.equal(sameLanguageCollapsed.complete, false, 'same-language renditions must not disappear');
  assert.ok(sameLanguageCollapsed.problems.some(row => row.startsWith('multi_audio_player_collapsed:')));
  assert.ok(sameLanguageCollapsed.problems.some(row => row.startsWith('integrated_subtitle_player_collapsed:')));
  const sameLanguagePreserved = assessNativeEvidence([writeLog(tmp, 'same-language-preserved',
    baseEvidence(sameLanguageRecords(2, 2), routePhases))]);
  assert.equal(sameLanguagePreserved.complete, true, JSON.stringify(sameLanguagePreserved.problems));
  assert.equal(sameLanguagePreserved.stats.multiAudioVerified, 1);
  assert.equal(sameLanguagePreserved.stats.multiAudioLanguageVerified, 1);
  assert.equal(sameLanguagePreserved.stats.integratedSubtitleVerified, 1);
  const wrongAudioLanguage = assessNativeEvidence([writeLog(tmp, 'same-count-wrong-language',
    baseEvidence(sameLanguageRecords(2, 2, 'ZW4'), routePhases))]);
  assert.equal(wrongAudioLanguage.complete, false);
  assert.ok(wrongAudioLanguage.problems.some(row => row.startsWith('multi_audio_language_collapsed:')));


  // Terminal observations must not be joined across indistinguishable retries.
  const duplicateGood = routeRecords('movie', 2, 2);
  const duplicateBadPlayer = routeRecords('movie', 1, 2);
  const duplicateBadTransport = routeRecords('movie', 2, 1);
  const duplicateMissingSubtitle = duplicateGood.map(row =>
    row.startsWith('FIELD_NATIVE_PLAYER ') ? row.replace(' subtitle_track_languages64=ZnI', '') : row);
  const duplicateTransportState = duplicateGood.map(row =>
    row.startsWith('FIELD_NATIVE_TRANSPORT ') ? row.replace('state=ok', 'state=error') : row);
  for (const [name, first, second, kind] of [
    ['player-forward', duplicateBadPlayer, duplicateGood, 'player'],
    ['player-reverse', duplicateGood, duplicateBadPlayer, 'player'],
    ['transport-forward', duplicateBadTransport, duplicateGood, 'transport'],
    ['transport-reverse', duplicateGood, duplicateBadTransport, 'transport'],
    ['missing-player-field', duplicateMissingSubtitle, duplicateGood, 'player'],
    ['different-transport-state', duplicateTransportState, duplicateGood, 'transport'],
  ]) {
    const result = assessNativeEvidence([writeLog(tmp, 'duplicate-' + name,
      baseEvidence([...first, ...second], routePhases))]);
    assert.equal(result.complete, false, name);
    assert.ok(result.problems.includes('conflicting_media_observation:' + kind + ':tv:sinners-2025:test:movie:0'), name);
    assert.equal(result.stats.ambiguousMediaProbes, 1);
    assert.equal(result.stats.multiAudioVerified, 0);
    assert.equal(result.stats.integratedSubtitleVerified, 0);
  }
  const exactDuplicates = assessNativeEvidence([writeLog(tmp, 'duplicate-identical',
    baseEvidence([...duplicateGood, ...duplicateGood], routePhases))]);
  assert.equal(exactDuplicates.complete, true, JSON.stringify(exactDuplicates.problems));
  assert.equal(exactDuplicates.stats.ambiguousMediaProbes, 0);
  assert.equal(exactDuplicates.stats.multiAudioVerified, 1);

  console.log('native evidence completeness execution-floor, quality, scope, numeric, rendition and duplicate tests passed');
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}
