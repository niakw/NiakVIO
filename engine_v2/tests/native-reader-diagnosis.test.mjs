import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const script = path.join(root, 'engine_v2/scripts/diagnose-native-reader.mjs');
const b64 = (value) => Buffer.from(String(value)).toString('base64url');
function containsExactHost(value, forbiddenHost) {
  const wanted = String(forbiddenHost || '').trim().toLowerCase();
  if (!wanted) return false;
  if (typeof value === 'string') {
    const text = value.trim();
    if (text.toLowerCase() === wanted) return true;
    try { if (new URL(text).hostname.toLowerCase() === wanted) return true; } catch {}
    return text.split(/[^A-Za-z0-9.-]+/).some((token) => token.toLowerCase() === wanted);
  }
  if (Array.isArray(value)) return value.some((item) => containsExactHost(item, wanted));
  if (value && typeof value === 'object') {
    return Object.entries(value).some(([key, item]) =>
      containsExactHost(key, wanted) || containsExactHost(item, wanted));
  }
  return false;
}
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'niakvio-reader-brain-'));
try {
  const log = path.join(tmp, 'tv-native-corpus-sinners-2025.log');
  const output = path.join(tmp, 'brain.json');
  const common = [
    'FIELD_NATIVE_EVIDENCE_INSTRUMENTED client=tv',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=ui-launched screenshot=a.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=repository-load screenshot=repo-a.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=repository-http-request screenshot=repo-http-a.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=repository-http-response screenshot=repo-http-b.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=repository-loaded screenshot=repo-b.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=provider-load-state screenshot=repo-c.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=corpus-begin screenshot=b.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=provider-loading screenshot=c.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=provider-result screenshot=d.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=player-start screenshot=e.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=player-result screenshot=f.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=corpus-end screenshot=g.png bytes=100',
    'FIELD_NATIVE_REPOSITORY_LOAD_BEGIN client=tv fixture=sinners-2025 expected=2 manifest_host=raw.githubusercontent.com',
    'FIELD_NATIVE_REPOSITORY_HTTP_REQUEST client=tv kind=manifest method=GET endpoint=https://raw.githubusercontent.com/niakw/NiakVIO/sha/manifest.json request_header_names=accept',
    'FIELD_NATIVE_REPOSITORY_HTTP_RESPONSE client=tv kind=manifest method=GET endpoint=https://raw.githubusercontent.com/niakw/NiakVIO/sha/manifest.json status=200 duration_ms=20 response_header_names=content-type source=network',
    'FIELD_NATIVE_REPOSITORY_LOAD_RESULT client=tv fixture=sinners-2025 expected=2 loaded=2',
    `FIELD_NATIVE_PROVIDER_LOAD_RESULT client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} manifest_enabled=true runtime_enabled=true metadata_match=true`,
    `FIELD_NATIVE_PROVIDER_LOAD_RESULT client=tv fixture=sinners-2025 provider64=${b64('PURSTREAM')} manifest_enabled=true runtime_enabled=true metadata_match=true`,
    'FIELD_NATIVE_CORPUS_BEGIN client=tv fixture=sinners-2025 providers=2',
    `FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} request_type=movie`,
    `FIELD_NATIVE_RESULT client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} request_type=movie enabled=true duration_ms=1 count=2`,
    `FIELD_NATIVE_PLAYER_BEGIN client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} request_type=movie index=0`,
    `FIELD_NATIVE_PLAYER client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} request_type=movie index=0 state=error engine=media3 http_status=403 failure_stage=http_access duration_seconds=0 host64=${b64('zip.example')} error_class64=${b64('PlaybackException')} error_code64=${b64('ERROR_CODE_IO_BAD_HTTP_STATUS')} exception_chain64=${b64('InvalidResponseCodeException')} response_header_names64=${b64('content-type,date')}`,
    `FIELD_NATIVE_PLAYER_BEGIN client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} request_type=movie index=1`,
    `FIELD_NATIVE_PLAYER client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} request_type=movie index=1 state=short_media engine=media3 http_status=0 failure_stage=duration_identity duration_seconds=20 host64=${b64('media.example')} error_class64=${b64('')} error_code64=${b64('')} exception_chain64=${b64('')} response_header_names64=${b64('')}`,
    `FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=sinners-2025 provider64=${b64('PURSTREAM')} request_type=movie`,
    `FIELD_NATIVE_RESULT client=tv fixture=sinners-2025 provider64=${b64('PURSTREAM')} request_type=movie enabled=true duration_ms=1 count=1`,
    `FIELD_NATIVE_PLAYER_BEGIN client=tv fixture=sinners-2025 provider64=${b64('PURSTREAM')} request_type=movie index=0`,
    `FIELD_NATIVE_PLAYER client=tv fixture=sinners-2025 provider64=${b64('PURSTREAM')} request_type=movie index=0 state=ready engine=media3 http_status=0 failure_stage=none video_width=1280 video_height=720 audio_track_count=1 duration_seconds=8220 host64=${b64('media.example')} error_class64=${b64('')} error_code64=${b64('')} exception_chain64=${b64('')} response_header_names64=${b64('')}`,
    'FIELD_NATIVE_CORPUS_END client=tv fixture=sinners-2025 errors=0',
  ];
  fs.writeFileSync(log, common.join('\n') + '\n');
  const run = spawnSync(process.execPath, [script, '--output', output, log], { cwd: root, encoding: 'utf8' });
  assert.equal(run.status, 0, run.stderr + run.stdout);
  const data = JSON.parse(fs.readFileSync(output, 'utf8'));
  assert.equal(data.brainVersion, 7);
  assert.equal(data.schemaVersion, 5);
  // The SHA of the actual official Nuvio client build is independent from
  // NiakVIO's commit and the provider-JS content hash. Older reports stay
  // unknown; do not infer the user-installed TV version from a native run.
  assert.equal(data.officialClientSha, '');
  const headOut = path.join(tmp, 'brain-pinned-client.json');
  const officialHead = 'c'.repeat(40);
  const pinned = spawnSync(process.execPath, [
    script, '--output', headOut, '--official-client-sha', officialHead, log,
  ], { cwd: root, encoding: 'utf8' });
  assert.equal(pinned.status, 0, pinned.stderr + pinned.stdout);
  const pinnedData = JSON.parse(fs.readFileSync(headOut, 'utf8'));
  assert.equal(pinnedData.officialClientSha, officialHead);
  assert.equal(pinnedData.readerObserved, data.readerObserved);
  assert.equal(pinnedData.evidenceComplete, data.evidenceComplete);
  const forged = spawnSync(process.execPath, [
    script, '--output', path.join(tmp, 'forged-head.json'),
    '--official-client-sha', 'https://private.invalid/SECRET', log,
  ], { cwd: root, encoding: 'utf8' });
  assert.notEqual(forged.status, 0);
  assert.equal(fs.existsSync(path.join(tmp, 'forged-head.json')), false);
  assert.equal(data.evidenceComplete, true);
  assert.equal(data.policy.evidenceUsable, true);
  assert.equal(data.policy.learningAllowed, false);
  assert.equal(data.policy.repairPlanningAllowed, false);
  assert.equal(data.policy.providerMutationRequiresCrossClientConsensus, true);
  assert.equal(data.crossClientProviderFailureGroups, 0);
  assert.equal(data.policy.providerLoadJsMutationAllowed, false);
  assert.equal(data.readerObserved, 3);
  // Brain must not confuse HTTP success with an executable episodes.js.
  // This is a generic response-shape observation, not a WAF verdict or
  // authority to mutate an Anime-Sama-specific provider.
  const scriptShapeLog = path.join(tmp, 'tv-script-html-shape.log');
  const scriptShapeOutput = path.join(tmp, 'tv-script-html-shape.json');
  const beforeMoviesDriveResult = common.find((line) =>
    line.startsWith('FIELD_NATIVE_RESULT client=tv') && line.includes('provider64=' + b64('MOVIESDRIVE')));
  assert.ok(beforeMoviesDriveResult);
  const syntheticShapes = [
    'D/PluginRuntime: Fetch result: 404  url=https://source.invalid/catalogue/example/saison1/vf/episodes.js bodyLen=3 bodyPreview=404',
    'D/PluginRuntime: Fetch result: 200 OK url=https://source.invalid/catalogue/example/saison1/vf/episodes.js bodyLen=700 bodyPreview=<!doctype html>',
    'D/PluginRuntime: Fetch result: 200 url=https://source.invalid/template-php/defaut/fetch.php bodyLen=700 bodyPreview=<!doctype html>',
    'D/PluginRuntime: Fetch result: 200 url=https://source.invalid/catalogue/example/other.js bodyLen=700 bodyPreview=<!doctype html>',
    'D/PluginRuntime: Fetch result: 200 url=https://source.invalid/catalogue/example/vostfr/sources.js bodyLen=500 bodyPreview=var videos = []',
  ];
  const beforePurstreamResult = common.find((line) =>
    line.startsWith('FIELD_NATIVE_RESULT client=tv') && line.includes('provider64=' + b64('PURSTREAM')));
  assert.ok(beforePurstreamResult);
  // A high-retry first provider must not hide the next provider's source fault.
  const laterProviderShape = 'D/PluginRuntime: Fetch result: 410 Gone url=https://other.invalid/catalogue/example/sources.js bodyLen=4 bodyPreview=Gone';
  fs.writeFileSync(scriptShapeLog, common.flatMap((line) =>
    line === beforeMoviesDriveResult
      ? [...syntheticShapes, ...Array(40).fill(syntheticShapes[0]), ...Array(40).fill(syntheticShapes[1]), line]
      : line === beforePurstreamResult ? [laterProviderShape, line] : [line]
  ).join('\n') + '\n');
  const scriptShapeRun = spawnSync(process.execPath,
    [script, '--output', scriptShapeOutput, scriptShapeLog], {cwd: root, encoding: 'utf8'});
  assert.equal(scriptShapeRun.status, 0, scriptShapeRun.stderr + scriptShapeRun.stdout);
  const scriptShape = JSON.parse(fs.readFileSync(scriptShapeOutput, 'utf8'));
  const shapeRows = scriptShape.sourceScriptShapeDiagnostics;
  assert.equal(shapeRows.length, 3);
  assert.deepEqual(shapeRows.map((x) => x.pattern), ['script_http_missing', 'script_html_2xx', 'script_http_missing']);
  assert.deepEqual(shapeRows.map((x) => x.httpStatusClass), ['4xx', '2xx', '4xx']);
  assert.deepEqual(shapeRows.map((x) => x.provider), ['moviesdrive', 'moviesdrive', 'purstream']);
  assert.ok(shapeRows.every((x) => x.requestType === 'movie' && x.fixture === 'sinners-2025'
    && x.providerJsMutationAllowed === false && x.publicationAuthority === false
    && x.coreOrManifestProposalAllowed === false));
  assert.equal(JSON.stringify(shapeRows).includes('https://'), false);
  assert.equal(JSON.stringify(shapeRows).includes('source.invalid'), false);
  assert.equal(JSON.stringify(shapeRows).includes('other.invalid'), false);
  // A known 200 with JavaScript-looking body never implies an HTML mismatch.
  // Likewise unrelated .js assets and HTML returned from a PHP search endpoint
  // must not borrow the episodes.js response classification.


  assert.equal(data.readerHealthy, 1);

  // A reader's READY event is not evidence that the actual returned stream
  // has been identified as the requested episode. Correlate only current
  // same-file TV provider+fixture identity-gate telemetry (allowlisted enums).
  const identityLog = path.join(tmp, 'tv-identity-join-marker.log');
  const identityOutput = path.join(tmp, 'tv-identity-join-marker.json');
  const scopedIdentity = 'FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN client=tv provider=purstream fixture=sinners-2025 request_type=movie exact_provider_bytes=true exact_stream_join=false identity_matches=0 transport_verified=false complete=false native_streams=1 hash_correlations=1 identity_unknown_hash_correlations=1 healthy_player_hash_correlations=1 hls_chain_hash_correlations=1 blocking_stage=stream_identity_unverified raw_address_retained=false';
  fs.writeFileSync(identityLog, [...common, scopedIdentity].join('\n') + '\n');
  const identityRun = spawnSync(process.execPath,
    [script,'--output',identityOutput,identityLog],{cwd:root,encoding:'utf8'});
  assert.equal(identityRun.status,0,identityRun.stderr+identityRun.stdout);
  const identityReport=JSON.parse(fs.readFileSync(identityOutput,'utf8'));
  assert.equal(identityReport.readerHealthy,1);
  assert.equal(identityReport.nativeIdentityJoinObserved,1);
  assert.equal(identityReport.nativeIdentityJoinComplete,0);
  assert.equal(identityReport.nativeIdentityJoinIncomplete,1);
  const observedIdentity=identityReport.nativeIdentityJoinDiagnostics[0];
  assert.equal(observedIdentity.blockingStage,'stream_identity_unverified');
  assert.equal(observedIdentity.requestType,'movie');
  // Archived real-TV joins did not contain request_type. Restore only the
  // native observed route type, never infer it from fixture title or TMDB.
  const legacyLog=path.join(tmp,'tv-legacy-movie-identity.log');
  const legacyOutput=path.join(tmp,'tv-legacy-movie-identity.json');
  const legacyMarker=scopedIdentity.replace(' request_type=movie','');
  fs.writeFileSync(legacyLog,[...common,legacyMarker].join('\n')+'\n');
  const legacyRun=spawnSync(process.execPath,[script,'--output',legacyOutput,legacyLog],
    {cwd:root,encoding:'utf8'});
  assert.equal(legacyRun.status,0,legacyRun.stderr+legacyRun.stdout);
  const legacy=JSON.parse(fs.readFileSync(legacyOutput,'utf8'));
  const restored=legacy.nativeIdentityJoinDiagnostics.find(row=>row.provider==='purstream');
  assert.equal(restored.requestType,'movie');
  assert.equal(restored.complete,false);
  assert.equal(legacy.nativeProofDebtTasks.find(row=>row.provider==='purstream')
    .nextEvidenceTool,'provider_owned_movie_title_and_runtime');
  assert.equal(legacy.nativeProofDebtTasks.find(row=>row.provider==='purstream')
    .providerJsMutationAllowed,false);
  // A probe or another provider/fixture cannot override the declared route.
  const scopedRoute='FIELD_NATIVE_RESULT client=tv fixture=sinners-2025 provider64='
    +b64('PURSTREAM')+' route_mode=';
  const excludedLog=path.join(tmp,'tv-probe-route-excluded.log');
  const excludedOutput=path.join(tmp,'tv-probe-route-excluded.json');
  fs.writeFileSync(excludedLog,[...common,legacyMarker,
    scopedRoute+'capability_probe request_type=anime enabled=true count=1',
    'FIELD_NATIVE_RESULT client=tv fixture=other-fixture provider64='+b64('PURSTREAM')
      +' route_mode=declared request_type=anime enabled=true count=1',
  ].join('\n')+'\n');
  const excludedRun=spawnSync(process.execPath,[script,'--output',excludedOutput,excludedLog],
    {cwd:root,encoding:'utf8',env:{...process.env,NIAKVIO_BRAIN_NONBLOCKING:'1'}});
  assert.equal(excludedRun.status,0,excludedRun.stderr+excludedRun.stdout);
  const excluded=JSON.parse(fs.readFileSync(excludedOutput,'utf8'));
  assert.equal(excluded.evidenceComplete,false); // deliberately incomplete adversarial trace
  assert.equal(excluded.policy.productionWritesAllowed,false);
  assert.equal(excluded.nativeIdentityJoinDiagnostics.find(row=>row.provider==='purstream')
    .requestType,'movie');
  // Opposing declared route types in the same execution invalidate the type
  // AND a positive join rather than arbitrarily selecting the last marker.
  const conflictLog=path.join(tmp,'tv-native-route-type-conflict.log');
  const conflictOutput=path.join(tmp,'tv-native-route-type-conflict.json');
  fs.writeFileSync(conflictLog,[...common,legacyMarker,
    scopedRoute+'declared request_type=anime enabled=true count=1',
  ].join('\n')+'\n');
  const conflictRun=spawnSync(process.execPath,[script,'--output',conflictOutput,conflictLog],
    {cwd:root,encoding:'utf8',env:{...process.env,NIAKVIO_BRAIN_NONBLOCKING:'1'}});
  assert.equal(conflictRun.status,0,conflictRun.stderr+conflictRun.stdout);
  const conflict=JSON.parse(fs.readFileSync(conflictOutput,'utf8'));
  assert.equal(conflict.evidenceComplete,false); // inconsistent declared category is not valid corpus
  assert.equal(conflict.policy.productionWritesAllowed,false);
  const routeConflict=conflict.nativeIdentityJoinDiagnostics.find(row=>row.provider==='purstream');
  assert.equal(routeConflict.requestType,'unknown');
  assert.equal(routeConflict.complete,false);
  assert.equal(routeConflict.blockingStage,'conflicting_evidence');
  assert.notEqual(conflict.nativeProofDebtTasks.find(row=>row.provider==='purstream')
    .nextEvidenceTool,'provider_owned_movie_title_and_runtime');
  assert.ok(identityReport.nativeProofDebtTasks.some(row=>row.provider==='purstream'
    && row.nextEvidenceTool==='provider_owned_movie_title_and_runtime'
    && row.providerJsMutationAllowed===false));
  assert.equal(observedIdentity.hashCorrelations,1);
  assert.equal(observedIdentity.identityUnknownHashCorrelations,1);
  assert.equal(observedIdentity.publicationAuthority,false);
  const playerIdentity=identityReport.observations.find(row=>row.observationLayer==='player'&&row.provider==='purstream');
  assert.ok(playerIdentity);
  assert.equal(playerIdentity.nativeIdentityJoinComplete,false);
  assert.equal(playerIdentity.nativeIdentityJoinBlockingStage,'stream_identity_unverified');
  assert.equal(playerIdentity.contentIdentityCertifiedFromReaderAlone,false);
  const missingIdentityPlayer=identityReport.observations.find(row=>row.observationLayer==='player'&&row.provider==='moviesdrive');
  assert.equal(missingIdentityPlayer.nativeIdentityJoinBlockingStage,'not_observed');
  assert.equal(JSON.stringify(identityReport.nativeIdentityJoinDiagnostics).includes('https://'),false);
  // Never copy an untrusted free-form marker field into Brain memory.
  const forgedLog=path.join(tmp,'tv-identity-forged.log');
  const forgedOutput=path.join(tmp,'tv-identity-forged.json');
  fs.writeFileSync(forgedLog,[...common,scopedIdentity.replace('blocking_stage=stream_identity_unverified','blocking_stage=https://secret.example/TOKEN')].join('\n')+'\n');
  const forgedRun=spawnSync(process.execPath,[script,'--output',forgedOutput,forgedLog],{cwd:root,encoding:'utf8'});
  assert.equal(forgedRun.status,0,forgedRun.stderr+forgedRun.stdout);
  const forgedIdentity=JSON.parse(fs.readFileSync(forgedOutput,'utf8'));
  assert.equal(forgedIdentity.nativeIdentityJoinDiagnostics[0].blockingStage,'unclassified');
  assert.equal(JSON.stringify(forgedIdentity.nativeIdentityJoinDiagnostics).includes('secret.example'),false);

  // A real-world failure mode: official NuvioTV returns READY and video
  // dimensions while independent HLS of the SAME stream replies 403. Brain
  // must not count this as healthy decoding or blame provider JS.
  const hls403 = `FIELD_NATIVE_TRANSPORT client=tv fixture=sinners-2025 provider64=${b64('PURSTREAM')} request_type=movie route_mode=declared index=0 state=dead kind=hls status=403 extm3u=false`;
  const readyConflictLog = path.join(tmp, 'tv-ready-independent-hls403.log');
  const readyConflictOutput = path.join(tmp, 'tv-ready-independent-hls403.json');
  fs.writeFileSync(readyConflictLog, [...common.slice(0, -1), hls403,
    common[common.length - 1]].join('\n') + '\n');
  const readyConflictRun = spawnSync(process.execPath,
    [script, '--output', readyConflictOutput, readyConflictLog],
    {cwd: root, encoding: 'utf8'});
  assert.equal(readyConflictRun.status, 0, readyConflictRun.stderr + readyConflictRun.stdout);
  const readyConflict = JSON.parse(fs.readFileSync(readyConflictOutput, 'utf8'));
  assert.equal(readyConflict.readerHealthy, 0);
  assert.equal(readyConflict.readerFailures, 3);
  assert.ok(readyConflict.observations.some((row) =>
    row.provider === 'purstream'
    && row.failureClass === 'playback_independent_transport_conflict'
    && row.failureDomain === 'unresolved_media'
    && row.providerMutationEligible === false
    && row.independentTransportStatus === 403
  ));
  // A peer index must not poison the healthy READY observed on stream 0.
  const peerConflictOutput = path.join(tmp, 'tv-ready-peer-hls403.json');
  const peerConflictLog = path.join(tmp, 'tv-ready-peer-hls403.log');
  fs.writeFileSync(peerConflictLog, [...common.slice(0, -1),
    hls403.replace('index=0', 'index=1'), common[common.length - 1]].join('\n') + '\n');
  const peerConflictRun = spawnSync(process.execPath,
    [script, '--output', peerConflictOutput, peerConflictLog],
    {cwd: root, encoding: 'utf8'});
  assert.equal(peerConflictRun.status, 0, peerConflictRun.stderr + peerConflictRun.stdout);
  const peerConflict = JSON.parse(fs.readFileSync(peerConflictOutput, 'utf8'));
  assert.equal(peerConflict.readerHealthy, 1);
  assert.equal(peerConflict.readerFailures, 2);
  // Android TV READY and plausible duration are not decoded playback when
  // width and height are zero. This remains an owner-unknown Brain diagnosis.
  const unverifiedLog = path.join(tmp, 'tv-video-format-unverified.log');
  const unverifiedOutput = path.join(tmp, 'tv-video-format-unverified.json');
  const unverifiedLines = common.map((line) =>
    line.startsWith('FIELD_NATIVE_PLAYER ') && line.includes(`provider64=${b64('PURSTREAM')}`)
      ? line.replace('video_width=1280 video_height=720', 'video_width=0 video_height=0')
      : line
  );
  fs.writeFileSync(unverifiedLog, unverifiedLines.join('\n') + '\n');
  spawnSync(process.execPath, [script, '--output', unverifiedOutput, unverifiedLog], {
    cwd: root, encoding: 'utf8',
  });
  const unverified = JSON.parse(fs.readFileSync(unverifiedOutput, 'utf8'));
  assert.equal(unverified.readerHealthy, 0);
  assert.equal(unverified.readerFailures, 3);
  assert.ok(unverified.observations.some((row) =>
    row.failureClass === 'playback_video_format_unverified' &&
    row.providerMutationEligible === false &&
    row.failureDomain === 'unresolved_media'
  ));
  assert.equal(data.readerFailures, 2);
  assert.equal(data.providerEligibleReaderFailures, 2);

  // Exact v35 family: production video decoded and the HLS master advertises
  // two audio languages + one subtitle. A TV audio count of zero is contradictory
  // because the Audio control had to exist for the probe to emit zero. Brain must
  // retain this as a harness observation failure, never as provider repair authority.
  const topologyLog = path.join(tmp, 'tv-track-topology-collapse.log');
  const topologyOutput = path.join(tmp, 'tv-track-topology-collapse.json');
  const topologyLines = [];
  for (const line of common) {
    if (line.startsWith('FIELD_NATIVE_PLAYER ') && line.includes(`provider64=${b64('PURSTREAM')}`)) {
      topologyLines.push(
        line.replace(
          'audio_track_count=1',
          `audio_track_count=0 audio_track_languages64=${b64('')} subtitle_track_count=-1 subtitle_track_languages64=${b64('')}`,
        ),
      );
      topologyLines.push(
        `FIELD_NATIVE_TRANSPORT client=tv fixture=sinners-2025 provider64=${b64('PURSTREAM')} request_type=movie route_mode=declared index=0 state=ok kind=hls status=200 extm3u=true hls_child_kind=media hls_chain_reason=media_playlist_child audio_track_count=2 audio_track_languages64=${b64('fr,en')} subtitle_track_count=1 subtitle_track_languages64=${b64('fr')}`,
      );
    } else {
      topologyLines.push(line);
    }
  }
  fs.writeFileSync(topologyLog, topologyLines.join('\n') + '\n');
  spawnSync(process.execPath, [script, '--output', topologyOutput, topologyLog], {
    cwd: root, encoding: 'utf8',
  });
  const topology = JSON.parse(fs.readFileSync(topologyOutput, 'utf8'));
  const collapsed = topology.observations.find((row) =>
    row.provider === 'purstream' && row.observationLayer === 'player');
  assert.ok(collapsed);
  assert.equal(collapsed.failureClass, 'playback_audio_ui_observer_empty');
  assert.equal(collapsed.failureDomain, 'harness_observation');
  assert.equal(collapsed.providerMutationEligible, false);
  assert.equal(collapsed.playerAudioTrackCount, 0);
  assert.equal(collapsed.transportAudioTrackCount, 2);
  assert.equal(collapsed.transportAudioTrackLanguages, 'fr,en');
  assert.equal(collapsed.transportSubtitleTrackCount, 1);
  assert.equal(collapsed.nativeMediaTransportKind, 'hls_media_child');
  assert.equal(topology.nativeIdentityJoinComplete, 0,
    'HLS reader stage never implies independently certified content');
  // A malformed/contradictory independent HLS topology cannot be relabeled
  // as a successfully reached native-media child, even with READY video.
  const malformedTopologyLog = path.join(tmp, 'tv-bad-hls-child.log');
  const malformedTopologyOut = path.join(tmp, 'tv-bad-hls-child-brain.json');
  fs.writeFileSync(malformedTopologyLog, topologyLines.map((line) =>
    line.includes('FIELD_NATIVE_TRANSPORT ') && line.includes('hls_chain_reason=')
      ? line.replace('hls_child_kind=media hls_chain_reason=media_playlist_child',
                     'hls_child_kind=multivariant hls_chain_reason=child_unexpected_multivariant')
      : line).join('\n') + '\n');
  const badTopologyRun = spawnSync(process.execPath, [
    script, '--output', malformedTopologyOut, malformedTopologyLog,
  ], {cwd:root,encoding:'utf8'});
  // A deliberately malformed HLS child makes the overall native evidence
  // incomplete (exit 2). The written diagnostic must still reject it as an
  // observed native media-child receipt.
  assert.ok([0,2].includes(badTopologyRun.status), badTopologyRun.stderr+badTopologyRun.stdout);
  assert.ok(fs.existsSync(malformedTopologyOut));
  const badTopologyReport = JSON.parse(fs.readFileSync(malformedTopologyOut,'utf8'));
  const badHls = badTopologyReport.observations.find(row =>
    row.provider==='purstream' && row.observationLayer==='player');
  assert.equal(badHls.nativeMediaTransportKind,'not_observed');
  assert.equal(topology.readerHealthy, 0);
  assert.equal(topology.providerEligibleReaderFailures, 2);
  assert.equal(topology.harnessObservationReaderFailures, 1);
  assert.equal(topology.unresolvedMediaReaderFailures, 0);
  assert.equal(topology.policy.productionWritesAllowed, false);

  // The actual Purstream/Oppenheimer failure family has Media3 subtitle
  // tracks while the integrated TV UI observer returns -1 (not observed).
  // This is a missing acceptance witness, NOT a client runtime crash, and
  // it must remain a blocking reader failure with zero provider authority.
  const subtitleLog = path.join(tmp, 'tv-subtitle-unobserved.log');
  const subtitleOutput = path.join(tmp, 'tv-subtitle-unobserved.json');
  const missingSubtitle = common.flatMap((line) => {
    if (line.startsWith('FIELD_NATIVE_PLAYER client=tv')
        && line.includes(`provider64=${b64('PURSTREAM')}`)) {
      return [
        line + ' subtitle_track_count=-1',
        `FIELD_NATIVE_TRANSPORT client=tv fixture=sinners-2025 provider64=${b64('PURSTREAM')} request_type=movie route_mode=declared index=0 state=ok kind=hls status=200 extm3u=true hls_child_kind=media hls_chain_reason=media_playlist_child audio_track_count=1 subtitle_track_count=2 subtitle_track_languages64=${b64('en,fr')}`,
      ];
    }
    return [line];
  });
  fs.writeFileSync(subtitleLog, missingSubtitle.join('\\n')+'\\n');
  const subtitleRun = spawnSync(process.execPath, [
    script, '--output', subtitleOutput, subtitleLog,
  ], {cwd:root,encoding:'utf8',env:{...process.env,NIAKVIO_BRAIN_NONBLOCKING:'1'}});
  assert.equal(subtitleRun.status, 0, subtitleRun.stderr+subtitleRun.stdout);
  const subtitle = JSON.parse(fs.readFileSync(subtitleOutput,'utf8'));
  const subtitleRow = subtitle.observations.find(row =>
    row.provider==='purstream' && row.observationLayer==='player');
  assert.equal(subtitleRow.failureClass,'playback_subtitle_tracks_unverified');
  assert.equal(subtitleRow.failureDomain,'unresolved_media');
  assert.equal(subtitleRow.providerMutationEligible,false);
  assert.equal(subtitle.unresolvedMediaReaderFailures,1);
  assert.equal(subtitle.clientRuntimeReaderFailures,0);
  assert.equal(subtitle.readerFailures,3);
  assert.equal(subtitle.nativeIdentityJoinComplete,0);
  assert.equal(subtitle.providerOutcomes.find(row=>row.provider==='purstream')
    .unresolvedMediaFailures,1);
  assert.match(subtitleRun.stdout,/unresolved_media_failures=1/);
  assert.equal(subtitle.policy.productionWritesAllowed,false);
  assert.equal(subtitle.policy.providerLoadJsMutationAllowed,false);

  // Multiple evidence files can contain the same client/fixture/provider/index.
  // Never let one run's HLS expectations contaminate another run's player row.
  const isolatedLog = path.join(tmp, 'tv-track-topology-isolated-second-run.log');
  const isolatedOutput = path.join(tmp, 'tv-track-topology-isolated.json');
  fs.writeFileSync(isolatedLog, common.join('\n') + '\n');
  spawnSync(process.execPath, [
    script, '--output', isolatedOutput, topologyLog, isolatedLog,
  ], { cwd: root, encoding: 'utf8' });
  const isolated = JSON.parse(fs.readFileSync(isolatedOutput, 'utf8'));
  const purstreamRows = isolated.observations.filter((row) =>
    row.provider === 'purstream' && row.observationLayer === 'player');
  assert.equal(purstreamRows.length, 2);
  assert.equal(
    purstreamRows.filter((row) => row.failureClass === 'playback_audio_ui_observer_empty').length,
    1,
  );
  assert.equal(purstreamRows.filter((row) => row.failureClass === 'healthy').length, 1);

  assert.equal(data.clientRuntimeReaderFailures, 0);
  assert.equal(data.evidenceStats.providerLoads, 2);
  assert.equal(data.evidenceStats.repositoryHttpRequests, 1);
  assert.equal(data.providerLoadIssues.length, 0);
  // Single-client failures remain useful diagnostic observations, but the policy
  // above forbids learning/repair until an independent client corroborates them.
  const access = data.plans.find((row) => row.failureClass === 'playback_http_access');
  assert.ok(access);
  assert.equal(access.requestType, 'movie');
  assert.match(access.signature, /^movie:/);
  assert.equal(access.httpStatus, 403);
  assert.equal(access.hypotheses[0].id, 'replay-native-request-context');
  const short = data.plans.find((row) => row.failureClass === 'short_media');
  assert.ok(short);
  assert.equal(short.durationSeconds, 20);
  assert.equal(short.hypotheses[0].id, 'reject-short-or-preview-media');
  assert.equal(data.policy.requireFreshNativeReaderProofAfterRepair, true);
  assert.match(data.privacy, /No raw URLs/);
  assert.match(run.stdout, /FIELD_NATIVE_READER_BRAIN evidence_complete=true/);

  // A native 25-second timeout has no result/reader. It is still a Brain
  // outcome: retain the observed error and forbid provider mutation without
  // a proven causal owner. A later different provider must not erase it.
  const hardTimeoutLog = path.join(tmp, 'native-tv-hard-timeout.log');
  const hardTimeoutOutput = path.join(tmp, 'native-tv-hard-timeout.json');
  fs.writeFileSync(hardTimeoutLog, [
    ...common,
    `FIELD_NATIVE_ERROR client=tv fixture=sinners-2025 provider64=${b64('SADISFLIX')} request_type=movie route_mode=declared duration_ms=25000 error64=${b64('provider_hard_timeout_ms=25000')}`,
  ].join('\n') + '\n');
  spawnSync(process.execPath, [script, '--output', hardTimeoutOutput, hardTimeoutLog], {
    cwd: root, encoding: 'utf8',
  });
  const timeout = JSON.parse(fs.readFileSync(hardTimeoutOutput, 'utf8'));
  assert.equal(timeout.nativeExecutionDiagnosticObserved, 1);
  const sadisOutcome = timeout.providerOutcomes.find((row) => row.provider === 'sadisflix');
  assert.ok(sadisOutcome, 'selected native provider timeout must not disappear from Brain outcomes');
  assert.equal(sadisOutcome.nativeExecutionTimeouts, 1);
  assert.equal(sadisOutcome.failures, 1);
  assert.equal(sadisOutcome.providerEligibleFailures, 0);
  assert.equal(sadisOutcome.failureClasses.provider_hard_timeout, 1);
  assert.equal(timeout.policy.providerMutationRequiresCrossClientConsensus, true);
  assert.equal(timeout.policy.productionWritesAllowed, false);
  assert.equal(timeout.nativeExecutionDiagnostics[0].providerJsMutationAllowed, false);

  // Real NuvioTV UI selection is different from directly invoking the
  // installed JS. An omitted provider belongs to client/plugin state or the
  // manifest media-type gate, not a provider extraction repair.
  const selectionLog = path.join(tmp, 'native-tv-app-selection.log');
  const selectionOutput = path.join(tmp, 'native-tv-app-selection.json');
  const selectionFixture = common
    .filter((line) => !line.includes(`provider64=${b64('MOVIESDRIVE')}`) ||
      (!line.startsWith('FIELD_NATIVE_PLAYER ') &&
       !line.startsWith('FIELD_NATIVE_PLAYER_BEGIN ')))
    .map((line) => line.includes(`provider64=${b64('MOVIESDRIVE')}`) &&
      line.startsWith('FIELD_NATIVE_RESULT ')
      ? line.replace('count=2', 'count=0')
      : line);
  selectionFixture.splice(
    selectionFixture.findIndex((line) => line.startsWith('FIELD_NATIVE_RESULT ') &&
      line.includes(`provider64=${b64('MOVIESDRIVE')}`)),
    0,
    `FIELD_NATIVE_PROVIDER_APP_SELECTION client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} eligible=false plugins_enabled=true runtime_enabled=false manifest_enabled=true supported_type=true request_type=movie reason=scraper_disabled_locally`,
  );
  selectionFixture.push(
    `FIELD_NATIVE_PROVIDER_APP_SELECTION client=tv fixture=sinners-2025 provider64=${b64('PURSTREAM')} eligible=true plugins_enabled=true runtime_enabled=true supported_type=true request_type=movie`,
    `FIELD_NATIVE_PROVIDER_APP_SELECTION client=tv fixture=sinners-2025 provider64=${b64('PURSTREAM')} eligible=false request_type=movie reason=https://private.example/?token=SHOULD_NOT_PERSIST`,
  );
  fs.writeFileSync(selectionLog, selectionFixture.join('\n') + '\n');
  const selected = spawnSync(process.execPath, [script, '--output', selectionOutput, selectionLog], {
    cwd: root, encoding: 'utf8',
  });
  const selectionData = JSON.parse(fs.readFileSync(selectionOutput, 'utf8'));
  assert.equal(selectionData.appSelectionObserved, 2);
  assert.equal(selectionData.appSelectionObservations[0].provider, 'moviesdrive');
  assert.equal(selectionData.appSelectionObservations[0].eligible, false);
  assert.equal(selectionData.appSelectionObservations[0].runtimeEnabled, false);
  assert.equal(selectionData.appSelectionObservations[1].eligible, true);
  assert.equal(selectionData.appSelectionObservations[0].proofAuthority, false);
  assert.equal(selectionData.policy.clientSelectionProviderJsMutationAllowed, false);
  assert.doesNotMatch(JSON.stringify(selectionData.appSelectionObservations), /private\.example|SHOULD_NOT_PERSIST/);
  // An incomplete corpus may describe an app-selection observation, but must
  // never turn it into accepted Brain issue memory or a repair candidate.
  if (selectionData.evidenceComplete) {
    assert.equal(selected.status, 0, selected.stderr + selected.stdout);
    assert.equal(selectionData.appSelectionFailures, 1);
    assert.equal(selectionData.appSelectionIssues[0].failureClass, 'client_scraper_disabled_locally');
    assert.equal(selectionData.appSelectionIssues[0].providerJsMutationAllowed, false);
    assert.equal(selectionData.appSelectionIssues[0].coreOrManifestProposalAllowed, false);
    assert.equal(selectionData.policy.repositoryLearningAllowed, false);
    assert.equal(selectionData.providerLoadActionableFailures, 0);
  } else {
    assert.equal(selectionData.appSelectionIssues.length, 0);
    assert.equal(selectionData.policy.clientSelectionDiagnosticLearningAllowed, false);
  }

  // A real native zero-stream result is not a provider-JS fix instruction.
  // The transient QuickJS diagnostic contributes one sanitized, non-authorizing
  // observation to the Brain backlog, even when there is no media player.
  const jsLog = path.join(tmp, 'tv-quickjs-zero.log');
  const jsOutput = path.join(tmp, 'tv-quickjs-zero.json');
  const noMedia = common
    .filter((line) => !line.includes(`provider64=${b64('MOVIESDRIVE')}`) ||
      (!line.startsWith('FIELD_NATIVE_PLAYER ') &&
       !line.startsWith('FIELD_NATIVE_PLAYER_BEGIN ')))
    .map((line) => line.includes(`provider64=${b64('MOVIESDRIVE')}`) &&
      line.startsWith('FIELD_NATIVE_RESULT ')
      ? line.replace('count=2', 'count=0')
      : line);
  const resultAt = noMedia.findIndex((line) => line.startsWith('FIELD_NATIVE_RESULT ') &&
    line.includes(`provider64=${b64('MOVIESDRIVE')}`));
  assert.ok(resultAt >= 0);
  noMedia.splice(resultAt, 0,
    `FIELD_NATIVE_PROVIDER_APP_SELECTION client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} request_type=movie eligible=true plugins_enabled=true runtime_enabled=true manifest_enabled=true supported_type=true reason=selected`,
    `FIELD_NATIVE_QUICKJS_DIAGNOSTIC client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} phase=call category=none request_type=movie count=0`,
    `FIELD_NATIVE_QUICKJS_DIAGNOSTIC client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} phase=result category=none request_type=unknown count=0`,
    `FIELD_NATIVE_QUICKJS_DIAGNOSTIC client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} phase=error category=reference_error request_type=movie count=0`,
    `FIELD_NATIVE_QUICKJS_DIAGNOSTIC client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} phase=error category=https://secret.example/token=PRIVATE request_type=movie count=0`,
    `FIELD_NATIVE_RUNTIME_LOG_DIAGNOSTIC client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} phase=fetch_error category=dns_error http_class=unknown owner=client_runtime_unattributed provider_mutation_allowed=false proof_authority=false raw_content_logged=false`,
    `FIELD_NATIVE_RUNTIME_LOG_DIAGNOSTIC client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} phase=fetch_status category=none http_class=4xx resource_kind=episode_script response_shape=html_prefix owner=client_runtime_unattributed provider_mutation_allowed=false proof_authority=false raw_content_logged=false`,
    `FIELD_NATIVE_RUNTIME_LOG_DIAGNOSTIC client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} phase=fetch_error category=https://secret.example/token=PRIVATE http_class=unknown owner=client_runtime_unattributed provider_mutation_allowed=false proof_authority=false raw_content_logged=false`,
  );
  fs.writeFileSync(jsLog, noMedia.join('\n') + '\n');
  const jsRun = spawnSync(process.execPath, [script, '--output', jsOutput, jsLog], {
    cwd: root, encoding: 'utf8',
  });
  const jsData = JSON.parse(fs.readFileSync(jsOutput, 'utf8'));
  assert.equal(jsData.quickJsDiagnosticObserved, 3);
  assert.equal(jsData.quickJsDiagnostics[0].phase, 'call');
  assert.equal(jsData.quickJsDiagnostics[1].phase, 'result');
  assert.equal(jsData.quickJsDiagnostics[1].requestType, 'movie');
  assert.equal(jsData.quickJsDiagnostics[1].requestTypeProvenance, 'prior_observed_call');
  assert.equal(jsData.quickJsDiagnostics[2].category, 'reference_error');
  assert.equal(jsData.policy.quickJsDiagnosticProviderMutationAllowed, false);
  assert.doesNotMatch(JSON.stringify(jsData.quickJsDiagnostics), /secret\.example|PRIVATE/);
  assert.equal(jsData.quickJsUnverifiedObserved, 2);
  assert.equal(jsData.runtimeLogDiagnosticObserved, 2);
  assert.equal(jsData.runtimeLogUnattributedObserved, 2);
  assert.equal(jsData.runtimeLogDiagnostics[1].httpClass, '4xx');
  assert.equal(jsData.runtimeLogDiagnostics[1].resourceKindHint, 'episode_script');
  assert.equal(jsData.runtimeLogDiagnostics[1].responseShapeHint, 'html_prefix');
  assert.ok(jsData.runtimeLogUnattributedObservations.some((x) =>
    x.httpClass === '4xx' && x.resourceKindHint === 'episode_script'
    && x.responseShapeHint === 'html_prefix'
    && x.providerMutationEligible === false
    && x.nativePlaybackAuthority === false));
  assert.equal(jsData.nativeTransportAmbiguityObserved, 1);
  assert.equal(jsData.policy.nativeTransportAmbiguityProviderMutationAllowed, false);
  assert.equal(jsData.policy.nativeTransportDiagnosticLearningAllowed, true);
  assert.equal(jsData.providerOutcomes.find((x) => x.provider === 'moviesdrive')
    .failureClasses.native_client_transport_unattributed, 1);
  const transportPlan = jsData.plans.find((x) => x.provider === 'moviesdrive');
  assert.equal(transportPlan.action, 'compare_native_okhttp_with_same_work_node_before_repair');
  assert.equal(transportPlan.providerMutationEligible, false);
  assert.equal(transportPlan.coreOrManifestProposalAllowed, false);
  assert.equal(transportPlan.failureDomain, 'client_provider_execution_unresolved');
  assert.equal(transportPlan.nativeTransportUnattributed, true);
  assert.equal(jsData.nativeTransportAmbiguityPlans.length, 1);
  assert.equal(jsData.providerExtractionFailures, 0);
  assert.ok(jsData.observations.some((x) =>
    x.observationLayer === 'extraction' && x.provider === 'moviesdrive'
    && x.failureClass === 'media_extraction_gap'
    && x.providerMutationEligible === false
    && x.nativeTransportUnattributed === true
  ));
  assert.equal(jsData.crossClientProviderFailureGroups, 0);
  assert.ok(jsData.runtimeLogUnattributedObservations.every((x) =>
    x.diagnosticOnly === true &&
    x.failureDomain === 'client_runtime_unattributed' &&
    x.providerMutationEligible === false &&
    x.nativePlaybackAuthority === false &&
    x.proofAuthority === false));
  assert.doesNotMatch(JSON.stringify(jsData.runtimeLogDiagnostics), /secret\\.example|PRIVATE/);
  assert.equal(jsData.policy.quickJsDiagnosticLearningAllowed, true);
  assert.equal(jsData.policy.quickJsDiagnosticProviderMutationAllowed, false);
  assert.ok(jsData.observations.some((x) =>
    x.failureClass === 'native_quickjs_zero_stream' &&
    x.observationLayer === 'native_quickjs' &&
    x.providerMutationEligible === false &&
    x.nativeReaderEvidenceComplete === jsData.evidenceComplete
  ));
  // No player exists for a zero-stream provider. The runner must retain the
  // executed QuickJS failure as diagnostic evidence even when media proof is
  // intrinsically incomplete; it cannot grant repair or publication authority.
  const noReaderLog = path.join(tmp, 'tv-quickjs-no-reader.log');
  const noReaderOutput = path.join(tmp, 'tv-quickjs-no-reader.json');
  const noReaderLines = noMedia.filter((line) =>
    !line.startsWith('FIELD_NATIVE_PLAYER ') &&
    !line.startsWith('FIELD_NATIVE_PLAYER_BEGIN '));
  fs.writeFileSync(noReaderLog, noReaderLines.join('\n') + '\n');
  const noReaderRun = spawnSync(process.execPath,
    [script, '--output', noReaderOutput, noReaderLog],
    { cwd: root, encoding: 'utf8' });
  const noReaderData = JSON.parse(fs.readFileSync(noReaderOutput, 'utf8'));
  // Full trace capture can be complete even if no video player exists.
  // This field is diagnostic completeness, NEVER proof of media playback.
  assert.equal(noReaderData.evidenceComplete, true);
  assert.equal(noReaderData.readerObserved, 0);
  assert.equal(noReaderData.readerHealthy, 0);
  assert.equal(noReaderData.policy.productionWritesAllowed, false);
  assert.equal(noReaderData.policy.publicationAllowed, false);
  assert.equal(noReaderData.policy.quickJsDiagnosticProviderMutationAllowed, false);
  assert.equal(noReaderData.quickJsUnverifiedObserved, 2,
    JSON.stringify({
      app: noReaderData.appSelectionObservations?.length,
      appEligible: noReaderData.appSelectionObservations?.filter((x) => x.eligible).length,
      quick: noReaderData.quickJsDiagnostics?.length,
      quickCategories: noReaderData.quickJsDiagnostics?.map((x) => x.phase),
      extraction: noReaderData.extractionResultObserved,
      zero: noReaderData.extractionFailures,
      reader: noReaderData.readerObserved,
    }));
  assert.equal(noReaderData.policy.quickJsDiagnosticLearningAllowed, true);
  assert.equal(noReaderData.policy.quickJsDiagnosticProviderMutationAllowed, false);
  assert.ok(noReaderData.quickJsUnverifiedObservations.every((row) =>
    row.diagnosticOnly === true && row.providerMutationEligible === false
    && row.proofAuthority === false && row.nativePlaybackAuthority === false));

  // Spoofed QuickJS lines without a matching app-selected, actually-executed
  // zero-stream request must never enter the Brain diagnostic evidence.
  const unselectedLog = path.join(tmp, 'tv-quickjs-unselected.log');
  const unselectedOutput = path.join(tmp, 'tv-quickjs-unselected.json');
  fs.writeFileSync(unselectedLog, noReaderLines.filter((line) =>
    !line.startsWith('FIELD_NATIVE_PROVIDER_APP_SELECTION ')).join('\n') + '\n');
  spawnSync(process.execPath, [script, '--output', unselectedOutput, unselectedLog],
    { cwd: root, encoding: 'utf8' });
  const unselectedData = JSON.parse(fs.readFileSync(unselectedOutput, 'utf8'));
  assert.equal(unselectedData.quickJsUnverifiedObserved, 0);
  assert.equal(unselectedData.nativeTransportAmbiguityObserved, 0);
  const unselectedPlan = unselectedData.plans.find((x) => x.provider === 'moviesdrive');
  assert.equal(unselectedPlan.providerMutationEligible, true);
  assert.equal(unselectedData.runtimeLogUnattributedObserved, 2);
  // App selection is required for QuickJS causal ownership; global runtime
  // error enums remain unattributed and cannot restore provider authority.
  assert.ok(unselectedData.runtimeLogUnattributedObservations.every((x) =>
    x.providerMutationEligible === false && x.proofAuthority === false));

  // Global errors alone or QuickJS without a native result cannot create
  // an attribution shortcut; the transport ambiguity must be backed by the
  // selected, executed, zero-result native route.
  const noTransportLog = path.join(tmp, 'tv-no-transport.log');
  const noTransportOutput = path.join(tmp, 'tv-no-transport.json');
  fs.writeFileSync(noTransportLog, noReaderLines.filter((line) =>
    !line.startsWith('FIELD_NATIVE_RUNTIME_LOG_DIAGNOSTIC ')).join('\n') + '\n');
  spawnSync(process.execPath, [script, '--output', noTransportOutput, noTransportLog],
    { cwd: root, encoding: 'utf8' });
  const noTransportData = JSON.parse(fs.readFileSync(noTransportOutput, 'utf8'));
  assert.equal(noTransportData.nativeTransportAmbiguityObserved, 0);
  assert.equal(noTransportData.plans.find((x) => x.provider === 'moviesdrive').providerMutationEligible, true);

  // Real MeowTV #49528111043 causal shape: source-pinned Node minimal=2,
  // enriched=2, exact overlap=2, but official NuvioTV QuickJS returned zero.
  // Distinguish client/runtime differential from provider-local mutation
  // without claiming stream decoding or tampering with authoritative JS.
  const nodeDiffBase = noReaderLines.filter((line) =>
    !line.startsWith('FIELD_NATIVE_RUNTIME_LOG_DIAGNOSTIC '));
  const nodeDiffMarker =
    'FIELD_NATIVE_NODE_CONTEXT_DIFF client=tv provider=moviesdrive fixture=sinners-2025 ' +
    'relation=overlap_observed exact_url_overlap=2 origin_path_overlap=2 ' +
    'node_enriched_streams=2 node_minimal_streams=2 ' +
    'proof_authority=false publication_authority=false ' +
    'provider_mutation_allowed=false raw_address_retained=false';
  function checkNativeNodeDiff(marker, excluded = []) {
    const input = path.join(tmp, 'node-diff-' + String(Math.random()).slice(2) + '.log');
    const output = input + '.json';
    const rows = [...nodeDiffBase.filter(line =>
      !excluded.some(token => line.includes(token))), marker].filter(Boolean);
    fs.writeFileSync(input, rows.join('\n') + '\n');
    const result = spawnSync(process.execPath, [script, '--output', output, input],
      {cwd:root,encoding:'utf8'});
    assert.equal(result.status, 0, result.stderr + result.stdout);
    return JSON.parse(fs.readFileSync(output,'utf8'));
  }
  const nodeDiff = checkNativeNodeDiff(nodeDiffMarker);
  assert.equal(nodeDiff.nodePositiveNativeQuickJsZeroObserved, 1);
  assert.equal(nodeDiff.nativeTransportAmbiguityObserved, 1);
  assert.equal(nodeDiff.providerExtractionFailures, 0);
  assert.equal(nodeDiff.extractionFailures, 1);
  const differential = nodeDiff.plans.find(x=>x.provider==='moviesdrive');
  assert.equal(differential.exitReason, 'node_minimal_positive_native_quickjs_zero_same_fixture');
  assert.equal(differential.failureStage, 'node_native_provider_execution_differential');
  assert.equal(differential.providerMutationEligible, false);
  assert.equal(differential.coreOrManifestProposalAllowed, false);
  assert.equal(differential.nativePlaybackAuthority, false);
  assert.ok(nodeDiff.observations.some(x=>x.provider==='moviesdrive' &&
    x.observationLayer==='extraction' && x.returnedCount===0 &&
    x.providerMutationEligible===false &&
    x.failureDomain==='client_provider_execution_unresolved'));
  for (const changed of [
    nodeDiffMarker.replace('provider=moviesdrive','provider=other'),
    nodeDiffMarker.replace('fixture=sinners-2025','fixture=other-2025'),
    nodeDiffMarker.replace('node_minimal_streams=2','node_minimal_streams=0'),
    nodeDiffMarker.replace('exact_url_overlap=2','exact_url_overlap=true'),
    nodeDiffMarker.replace('relation=overlap_observed','relation=unknown'),
    nodeDiffMarker.replace('provider_mutation_allowed=false','provider_mutation_allowed=true'),
  ]) {
    const control = checkNativeNodeDiff(changed);
    assert.equal(control.nodePositiveNativeQuickJsZeroObserved, 0, changed);
    assert.equal(control.nativeTransportAmbiguityObserved, 0, changed);
    assert.equal(control.plans.find(x=>x.provider==='moviesdrive').providerMutationEligible, true, changed);
  }
  const missingQuickJs = checkNativeNodeDiff(nodeDiffMarker, ['phase=result']);
  assert.equal(missingQuickJs.nodePositiveNativeQuickJsZeroObserved, 0);
  assert.equal(missingQuickJs.plans.find(x=>x.provider==='moviesdrive').providerMutationEligible,true);
  const missingSelection = checkNativeNodeDiff(nodeDiffMarker, ['FIELD_NATIVE_PROVIDER_APP_SELECTION ']);
  assert.equal(missingSelection.nodePositiveNativeQuickJsZeroObserved, 0);
  assert.equal(missingSelection.plans.find(x=>x.provider==='moviesdrive').providerMutationEligible,true);
  assert.doesNotMatch(JSON.stringify(nodeDiff), /PRIVATE|secret.example/);
  console.log('NATIVE_NODE_QUICKJS_DIFFERENTIAL_OWNER_OK negative_controls=8 no_media_certification=true');

  const noResultLog = path.join(tmp, 'tv-no-quickjs-result.log');
  const noResultOutput = path.join(tmp, 'tv-no-quickjs-result.json');
  fs.writeFileSync(noResultLog, noReaderLines.filter((line) =>
    !line.includes('FIELD_NATIVE_QUICKJS_DIAGNOSTIC ') ||
    !line.includes('phase=result')).join('\n') + '\n');
  spawnSync(process.execPath, [script, '--output', noResultOutput, noResultLog],
    { cwd: root, encoding: 'utf8' });
  const noResultData = JSON.parse(fs.readFileSync(noResultOutput, 'utf8'));
  assert.equal(noResultData.nativeTransportAmbiguityObserved, 0);

  // A provider can fail after repository installation but before any execution/
  // reader route. Complete loading/network/traversal evidence makes this actionable
  // repository/Core evidence, not an incomplete lab.
  const loadFailure = path.join(tmp, 'provider-load-failure.log');
  const loadFailureOutput = path.join(tmp, 'provider-load-failure.json');
  fs.writeFileSync(loadFailure, [
    'FIELD_NATIVE_EVIDENCE_INSTRUMENTED client=tv',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=ui-launched screenshot=a.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=repository-load screenshot=b.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=repository-http-request screenshot=bh.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=repository-http-response screenshot=bi.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=repository-loaded screenshot=c.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=provider-load-state screenshot=d.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=corpus-begin screenshot=e.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=corpus-end screenshot=f.png bytes=100',
    'FIELD_NATIVE_REPOSITORY_LOAD_BEGIN client=tv fixture=sinners-2025 expected=1 manifest_host=raw.githubusercontent.com',
    'FIELD_NATIVE_REPOSITORY_HTTP_REQUEST client=tv kind=manifest method=GET endpoint=https://raw.githubusercontent.com/niakw/NiakVIO/sha/manifest.json request_header_names=accept',
    'FIELD_NATIVE_REPOSITORY_HTTP_RESPONSE client=tv kind=manifest method=GET endpoint=https://raw.githubusercontent.com/niakw/NiakVIO/sha/manifest.json status=200 duration_ms=20 response_header_names=content-type source=network',
    'FIELD_NATIVE_REPOSITORY_LOAD_RESULT client=tv fixture=sinners-2025 expected=1 loaded=0',
    `FIELD_NATIVE_PROVIDER_LOAD_ERROR client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} reason=missing_after_repository_install`,
    'FIELD_NATIVE_CORPUS_BEGIN client=tv fixture=sinners-2025 providers=1',
    `FIELD_NATIVE_PROVIDER_SKIPPED client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} enabled=false requested_type=movie reason=load_failure`,
    'FIELD_NATIVE_CORPUS_END client=tv fixture=sinners-2025 errors=0',
  ].join('\n') + '\n');
  const loadFailureRun = spawnSync(process.execPath, [script, '--output', loadFailureOutput, loadFailure], { cwd: root, encoding: 'utf8' });
  assert.equal(loadFailureRun.status, 0, loadFailureRun.stderr + loadFailureRun.stdout);
  const loadFailureData = JSON.parse(fs.readFileSync(loadFailureOutput, 'utf8'));
  assert.equal(loadFailureData.evidenceComplete, true);
  assert.equal(loadFailureData.readerObserved, 0);
  assert.equal(loadFailureData.providerLoadActionableFailures, 1);
  assert.deepEqual(loadFailureData.plans, []);
  assert.equal(loadFailureData.providerLoadIssues[0].failureClass, 'provider_repository_load_missing');
  assert.equal(loadFailureData.providerLoadIssues[0].providerJsMutationAllowed, false);
  assert.equal(loadFailureData.providerLoadIssues[0].coreOrManifestProposalAllowed, true);
  assert.equal(loadFailureData.providerLoadPriorities[0].layer, 'repository');
  assert.equal(loadFailureData.providerOutcomes[0].loadFailures, 1);
  assert.equal(loadFailureData.policy.repositoryLearningAllowed, true);
  assert.equal(loadFailureData.policy.providerLoadJsMutationAllowed, false);
  assert.match(loadFailureRun.stdout, /provider_load_failures=1/);

  // A whole repository can fail before any provider or player runs. The HTTP 404,
  // terminal repository error and per-provider fallout are still a complete proof.
  // The Brain may propose Core/repository work but must never generate provider JS.
  const installFailure = path.join(tmp, 'repository-install-failure.log');
  const installFailureOutput = path.join(tmp, 'repository-install-failure.json');
  fs.writeFileSync(installFailure, [
    'FIELD_NATIVE_EVIDENCE_INSTRUMENTED client=tv',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=ui-launched screenshot=a.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=repository-load screenshot=b.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=repository-http-request screenshot=c.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=repository-http-response screenshot=d.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=repository-load-error screenshot=e.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=provider-load-state screenshot=f.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=corpus-begin screenshot=g.png bytes=100',
    'FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase=corpus-end screenshot=h.png bytes=100',
    'FIELD_NATIVE_REPOSITORY_LOAD_BEGIN client=tv fixture=sinners-2025 expected=1 manifest_host=raw.githubusercontent.com',
    'FIELD_NATIVE_REPOSITORY_HTTP_REQUEST client=tv kind=manifest method=GET endpoint=https://raw.githubusercontent.com/niakw/NiakVIO/sha/manifest.json request_header_names=accept',
    'FIELD_NATIVE_REPOSITORY_HTTP_RESPONSE client=tv kind=manifest method=GET endpoint=https://raw.githubusercontent.com/niakw/NiakVIO/sha/manifest.json status=404 duration_ms=12 response_header_names=content-type source=network',
    `FIELD_NATIVE_REPOSITORY_LOAD_ERROR client=tv fixture=sinners-2025 reason=install_failed error64=${b64('HTTP 404')}`,
    `FIELD_NATIVE_PROVIDER_LOAD_ERROR client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} reason=repository_install_failed`,
    'FIELD_NATIVE_CORPUS_BEGIN client=tv fixture=sinners-2025 providers=1',
    `FIELD_NATIVE_PROVIDER_SKIPPED client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} enabled=false requested_type=movie reason=load_failure`,
    'FIELD_NATIVE_CORPUS_END client=tv fixture=sinners-2025 errors=0',
  ].join('\n') + '\n');
  const installFailureRun = spawnSync(process.execPath, [script, '--output', installFailureOutput, installFailure], { cwd: root, encoding: 'utf8' });
  assert.equal(installFailureRun.status, 0, installFailureRun.stderr + installFailureRun.stdout);
  const installFailureData = JSON.parse(fs.readFileSync(installFailureOutput, 'utf8'));
  assert.equal(installFailureData.evidenceComplete, true);
  assert.equal(installFailureData.evidenceStats.repositoryLoadFailures, 1);
  assert.equal(installFailureData.evidenceStats.repositoryHttpRequests, 1);
  assert.equal(installFailureData.readerObserved, 0);
  assert.equal(installFailureData.providerLoadActionableFailures, 1);
  assert.equal(installFailureData.providerLoadIssues[0].failureClass, 'provider_repository_load_error');
  assert.equal(installFailureData.providerLoadIssues[0].providerJsMutationAllowed, false);
  assert.equal(installFailureData.providerLoadIssues[0].coreOrManifestProposalAllowed, true);
  assert.deepEqual(installFailureData.plans, []);

  // The Android guest can report an unrecognized repository format while a
  // separate addon-logo request to the SAME host is DNS-blocked. This must
  // steer Brain to transport validation, not to a provider/Core patch.
  const dnsLog = path.join(tmp, 'repo-guest-dns-correlated.log');
  const dnsOutput = path.join(tmp, 'repo-guest-dns-correlated.json');
  const originalLoad = 'FIELD_NATIVE_PROVIDER_LOAD_ERROR client=tv fixture=sinners-2025';
  const logo = 'FIELD_NATIVE_ADDON_LOGO client=tv fixture=sinners-2025'
    + ' provider64=' + b64('MOVIESDRIVE')
    + ' state=error status=0 content_type64=' + b64('UnknownHostException')
    + ' host64=' + b64('raw.githubusercontent.com');
  fs.writeFileSync(dnsLog, fs.readFileSync(installFailure, 'utf8')
    .split('\n').filter(line => !line.includes('FIELD_NATIVE_REPOSITORY_HTTP_')).join('\n')
    .replace(b64('HTTP 404'), b64('Failed to parse repository: unrecognized format'))
    .replace(originalLoad, logo + '\n' + originalLoad));
  const dnsRun = spawnSync(process.execPath, [script, '--output', dnsOutput, dnsLog], {cwd: root, encoding: 'utf8'});
  assert.equal(dnsRun.status, 0, dnsRun.stderr + dnsRun.stdout);
  const dnsReport = JSON.parse(fs.readFileSync(dnsOutput, 'utf8'));
  assert.equal(dnsReport.evidenceComplete, true);
  assert.equal(dnsReport.providerLoadIssues.length, 1);
  assert.equal(dnsReport.providerLoadIssues[0].failureClass, 'provider_repository_transport_dns_correlated');
  assert.equal(dnsReport.providerLoadIssues[0].layer, 'repository_transport');
  assert.equal(dnsReport.providerLoadIssues[0].attribution, 'correlated_not_proven');
  assert.equal(dnsReport.providerLoadIssues[0].coreOrManifestProposalAllowed, false);
  assert.equal(dnsReport.providerLoadIssues[0].providerJsMutationAllowed, false);
  assert.equal(dnsReport.providerLoadPriorities[0].coreOrManifestProposalAllowed, false);
  assert.equal(dnsReport.policy.coreOrManifestLoadProposalAllowed, false);
  assert.deepEqual(dnsReport.plans, []);
  assert.equal(containsExactHost(dnsReport, 'raw.githubusercontent.com'), false,
    'transient repository host must never enter persisted Brain evidence');

  // A different host, or an independently observed HTTP status for the
  // manifest itself, must NOT be reclassified as a DNS fault.
  const otherLog = path.join(tmp, 'repo-guest-other-host.log');
  const otherOutput = path.join(tmp, 'repo-guest-other-host.json');
  fs.writeFileSync(otherLog, fs.readFileSync(dnsLog, 'utf8')
    .replace('host64=' + b64('raw.githubusercontent.com'), 'host64=' + b64('other.invalid')));
  const otherRun = spawnSync(process.execPath, [script, '--output', otherOutput, otherLog], {cwd: root, encoding: 'utf8'});
  assert.equal(otherRun.status, 0, otherRun.stderr + otherRun.stdout);
  const otherReport = JSON.parse(fs.readFileSync(otherOutput, 'utf8'));
  assert.equal(otherReport.providerLoadIssues[0].failureClass, 'provider_repository_load_error');
  assert.equal(otherReport.providerLoadIssues[0].coreOrManifestProposalAllowed, true);

  const httpLog = path.join(tmp, 'repo-guest-http-observed.log');
  const httpOutput = path.join(tmp, 'repo-guest-http-observed.json');
  // Restore a complete matched HTTP request+response rather than injecting
  // an orphan response: the independent evidence-completeness gate rejects it.
  fs.writeFileSync(httpLog, fs.readFileSync(installFailure, 'utf8')
    .replace(b64('HTTP 404'), b64('Failed to parse repository: unrecognized format'))
    .replace(originalLoad, logo + '\n' + originalLoad));
  const httpRun = spawnSync(process.execPath, [script, '--output', httpOutput, httpLog], {cwd: root, encoding: 'utf8'});
  assert.equal(httpRun.status, 0, httpRun.stderr + httpRun.stdout);
  assert.equal(JSON.parse(fs.readFileSync(httpOutput, 'utf8')).providerLoadIssues[0].failureClass,
    'provider_repository_load_error');

  // Metadata drift at load time belongs to manifest/Core semantics, never JS repair.
  const metadataFailure = path.join(tmp, 'provider-metadata-failure.log');
  const metadataFailureOutput = path.join(tmp, 'provider-metadata-failure.json');
  fs.writeFileSync(metadataFailure, fs.readFileSync(loadFailure, 'utf8')
    .replace('missing_after_repository_install', 'metadata_or_code_mismatch'));
  const metadataRun = spawnSync(process.execPath, [script, '--output', metadataFailureOutput, metadataFailure], { cwd: root, encoding: 'utf8' });
  assert.equal(metadataRun.status, 0, metadataRun.stderr + metadataRun.stdout);
  const metadataData = JSON.parse(fs.readFileSync(metadataFailureOutput, 'utf8'));
  assert.equal(metadataData.providerLoadIssues[0].failureClass, 'provider_repository_metadata_mismatch');
  assert.equal(metadataData.providerLoadIssues[0].layer, 'manifest_contract');
  assert.deepEqual(metadataData.plans, []);

  // A log can look structurally complete yet still be causally unusable if the
  // Nuvio media route was not recorded. The Brain must refuse to learn from it.
  const routeMissing = path.join(tmp, 'route-missing.log');
  const routeMissingOutput = path.join(tmp, 'route-missing.json');
  fs.writeFileSync(routeMissing, common.map((line) => line.replace(/ request_type=movie/g, '')).join('\n') + '\n');
  const routeRefused = spawnSync(process.execPath, [script, '--output', routeMissingOutput, routeMissing], { cwd: root, encoding: 'utf8' });
  assert.equal(routeRefused.status, 2, routeRefused.stderr + routeRefused.stdout);
  const routeRefusedData = JSON.parse(fs.readFileSync(routeMissingOutput, 'utf8'));
  assert.equal(routeRefusedData.evidenceComplete, false);
  assert.equal(routeRefusedData.policy.learningAllowed, false);
  assert.equal(routeRefusedData.policy.repairPlanningAllowed, false);
  assert.deepEqual(routeRefusedData.plans, []);
  assert.ok(routeRefusedData.evidenceProblems.some((problem) => problem.startsWith('invalid_request_type:')));

  // Likewise, direct PluginRuntime evidence without proof that Nuvio actually
  // installed/reconstructed the providers is no longer sufficient.
  const loadMissing = path.join(tmp, 'load-missing.log');
  const loadMissingOutput = path.join(tmp, 'load-missing.json');
  const withoutLoading = common.filter((line) =>
    !line.includes('repository-load') &&
    !line.includes('repository-loaded') &&
    !line.includes('repository-http') &&
    !line.includes('provider-load-state') &&
    !line.startsWith('FIELD_NATIVE_REPOSITORY_LOAD_') &&
    !line.startsWith('FIELD_NATIVE_REPOSITORY_HTTP_') &&
    !line.startsWith('FIELD_NATIVE_PROVIDER_LOAD_')
  );
  fs.writeFileSync(loadMissing, withoutLoading.join('\n') + '\n');
  const loadRefused = spawnSync(process.execPath, [script, '--output', loadMissingOutput, loadMissing], { cwd: root, encoding: 'utf8' });
  assert.equal(loadRefused.status, 2, loadRefused.stderr + loadRefused.stdout);
  const loadRefusedData = JSON.parse(fs.readFileSync(loadMissingOutput, 'utf8'));
  assert.equal(loadRefusedData.evidenceComplete, false);
  assert.equal(loadRefusedData.policy.learningAllowed, false);
  assert.deepEqual(loadRefusedData.plans, []);
  assert.ok(loadRefusedData.evidenceProblems.some((problem) => problem.startsWith('missing_repository_load:')));

  // Preserve the *native* terminal hard timeout even when QuickJS never
  // printed a result/error. It is NOT a zero stream or proof of provider fault.
  const separateHardTimeoutLog = path.join(tmp, 'tv-hard-timeout.log');
  const separateHardTimeoutOutput = path.join(tmp, 'tv-hard-timeout.json');
  const timeoutProvider64 = b64('MOVIESDRIVE');
  const hardBase = common.filter((line) =>
    !(line.startsWith('FIELD_NATIVE_RESULT ') &&
      line.includes(`provider64=${timeoutProvider64}`)) &&
    !(line.startsWith('FIELD_NATIVE_PLAYER ') &&
      line.includes(`provider64=${timeoutProvider64}`)) &&
    !(line.startsWith('FIELD_NATIVE_PLAYER_BEGIN ') &&
      line.includes(`provider64=${timeoutProvider64}`))
  );
  const beginIndex = hardBase.findIndex((line) =>
    line.startsWith('FIELD_NATIVE_PROVIDER_BEGIN ') &&
    line.includes(`provider64=${timeoutProvider64}`));
  assert.ok(beginIndex >= 0);
  hardBase.splice(beginIndex + 1, 0,
    'FIELD_NATIVE_ERROR client=tv fixture=sinners-2025 provider64='
      + timeoutProvider64 + ' request_type=movie route_mode=declared duration_ms=25000 error64='
      + b64('provider_hard_timeout_ms=25000'));
  fs.writeFileSync(separateHardTimeoutLog, hardBase.join('\n') + '\n');
  const timed = spawnSync(process.execPath, [script, '--output', separateHardTimeoutOutput, separateHardTimeoutLog], { cwd: root, encoding: 'utf8' });
  assert.equal(timed.status, 0, timed.stderr + timed.stdout);
  const timedData = JSON.parse(fs.readFileSync(separateHardTimeoutOutput, 'utf8'));
  assert.equal(timedData.nativeExecutionDiagnosticObserved, 1);
  assert.equal(timedData.nativeExecutionDiagnostics.length, 1);
  assert.deepEqual(
    [timedData.nativeExecutionDiagnostics[0].failureClass,
     timedData.nativeExecutionDiagnostics[0].observedDurationMs,
     timedData.nativeExecutionDiagnostics[0].configuredTimeoutMs],
    ['provider_hard_timeout', 25000, 25000],
  );
  assert.equal(timedData.nativeExecutionDiagnostics[0].providerJsMutationAllowed, false);
  assert.equal(timedData.nativeExecutionDiagnostics[0].nativePlaybackAuthority, false);
  assert.equal(timedData.nativeExecutionDiagnostics[0].proofAuthority, false);
  for (const secret of ['private.example', 'Bearer', 'SECRET']) {
    assert.equal(JSON.stringify(timedData.nativeExecutionDiagnostics).includes(secret), false);
  }

  // A synthetic official QuickJS control distinguishes normal immediate
  // delivery from a lost async Promise. It is never real provider/media proof.
  const promiseLog = path.join(tmp, 'tv-promise-control.log');
  const promiseOutput = path.join(tmp, 'tv-promise-control.json');
  fs.writeFileSync(promiseLog, [
    ...common,
    'FIELD_NATIVE_TV_PROMISE_CONTROL client=tv fixture=sinners-2025 sync_count=1 async_count=0 expected=1 test_only=true provider_media=false proof_authority=false',
    'FIELD_NATIVE_TV_PROMISE_CONTROL client=tv fixture=sinners-2025 sync_count=1 async_count=1 expected=1 test_only=false provider_media=false proof_authority=false',
    'FIELD_NATIVE_TV_PROMISE_CONTROL client=tv fixture=sinners-2025 sync_count=1 async_count=1 expected=1 test_only=true provider_media=false proof_authority=true',
    'FIELD_NATIVE_TV_PROMISE_CONTROL client=tv fixture=sinners-2025 sync_count=1 async_count=1 expected=1 test_only=true provider_media=false proof_authority=false url=https://private.example/?token=SECRET',
  ].join('\n') + '\n');
  const promiseRun = spawnSync(process.execPath, [script, '--output', promiseOutput, promiseLog], { cwd: root, encoding: 'utf8' });
  assert.equal(promiseRun.status, 0, promiseRun.stderr + promiseRun.stdout);
  const promiseData = JSON.parse(fs.readFileSync(promiseOutput, 'utf8'));
  assert.equal(promiseData.quickJsPromiseControls.length, 2);
  assert.equal(promiseData.quickJsPromiseControls[0].status, 'promise_delivery_gap');
  assert.equal(promiseData.quickJsPromiseControls[1].status, 'bridge_ok');
  assert.equal(promiseData.quickJsPromiseControls[0].proofAuthority, false);
  assert.equal(promiseData.quickJsPromiseControls[0].providerJsMutationAllowed, false);
  for (const secret of ['private.example', 'SECRET', 'https://']) {
    assert.equal(JSON.stringify(promiseData.quickJsPromiseControls).includes(secret), false);
  }

  // A real TV transcript returned media while the independent HLS probe got
  // HTTP 403; READY/duration with no video format is not certified playback.
  // The Brain must learn this without persisting signed URLs or hostnames.
  const terminalLog = path.join(tmp, 'tv-terminal-probe.log');
  const terminalOutput = path.join(tmp, 'tv-terminal-probe.json');
  fs.writeFileSync(terminalLog, [
    ...common,
    'FIELD_NATIVE_TRANSPORT client=tv fixture=sinners-2025 provider64='
      + b64('MOVIESDRIVE')
      + ' request_type=movie route_mode=declared index=0 state=dead kind=hls'
      + ' status=403 extm3u=false host64=' + b64('PRIVATE.example')
      + ' url=https://PRIVATE.example/token=SECRET headers=Bearer',
    'FIELD_NATIVE_PLAYER client=tv fixture=sinners-2025 provider64='
      + b64('MOVIESDRIVE')
      + ' request_type=movie route_mode=declared index=0 state=ready'
      + ' engine=nuvio-tv-production production_surface=true failure_stage=none'
      + ' duration_seconds=1435 video_width=0 video_height=0 audio_track_count=0',
  ].join('\n') + '\n');
  const terminalRun = spawnSync(process.execPath,
    [script, '--output', terminalOutput, terminalLog],
    { cwd: root, encoding: 'utf8',
      env: { ...process.env, NIAKVIO_BRAIN_NONBLOCKING: '1' } });
  assert.equal(terminalRun.status, 0, terminalRun.stderr + terminalRun.stdout);
  const terminal = JSON.parse(fs.readFileSync(terminalOutput, 'utf8'));
  assert.equal(terminal.terminalTransportDiagnosticObserved, 1);
  const blockedHls = terminal.terminalTransportDiagnostics[0];
  assert.equal(blockedHls.httpStatus, 403);
  assert.equal(blockedHls.kind, 'hls');
  assert.equal(blockedHls.source, 'independent-terminal-transport-probe');
  assert.equal(blockedHls.provider, 'moviesdrive');
  assert.equal(blockedHls.proofAuthority, false);
  assert.equal(blockedHls.providerJsMutationAllowed, false);
  const ready = terminal.observations.find(row => row.observationLayer === 'player'
    && row.state === 'ready' && row.provider === 'moviesdrive');
  assert.equal(ready.playerVideoFormatObserved, false);
  assert.equal(ready.playerAudioTrackCount, 0);
  for (const secret of ['PRIVATE.example', 'Bearer', 'SECRET', 'https://']) {
    assert.equal(JSON.stringify(terminal.terminalTransportDiagnostics).includes(secret), false);
  }

  // A 200 multivariant master is not valid terminal HLS if its first
  // variant returns another multivariant. This independent observation is
  // diagnosis only; it cannot authorize provider changes or certify decoding.
  const malformedLog = path.join(tmp, 'tv-hls-master-child-type.log');
  const malformedOutput = path.join(tmp, 'tv-hls-master-child-type.json');
  fs.writeFileSync(malformedLog, [
    ...common,
    'FIELD_NATIVE_TRANSPORT client=tv fixture=sinners-2025 provider64='
      + b64('MOVIESDRIVE')
      + ' request_type=movie route_mode=declared index=0 state=dead kind=hls'
      + ' status=200 extm3u=true hls_root_kind=multivariant'
      + ' hls_child_kind=multivariant hls_chain_reason=child_unexpected_multivariant'
      + ' host64=' + b64('PRIVATE.example')
      + ' url=https://PRIVATE.example/?token=SECRET headers=Bearer',
  ].join('\n') + '\n');
  const malformedRun = spawnSync(process.execPath,
    [script, '--output', malformedOutput, malformedLog],
    { cwd: root, encoding: 'utf8',
      env: { ...process.env, NIAKVIO_BRAIN_NONBLOCKING: '1' } });
  assert.equal(malformedRun.status, 0, malformedRun.stderr + malformedRun.stdout);
  const malformed = JSON.parse(fs.readFileSync(malformedOutput, 'utf8'));
  assert.equal(malformed.terminalTransportDiagnosticObserved, 1);
  const chain = malformed.terminalTransportDiagnostics[0];
  assert.equal(chain.httpStatus, 200);
  assert.equal(chain.state, 'dead');
  assert.equal(chain.hlsRootKind, 'multivariant');
  assert.equal(chain.hlsChildKind, 'multivariant');
  assert.equal(chain.hlsChainReason, 'child_unexpected_multivariant');
  assert.equal(chain.failureClass, 'hls_independent_child_manifest_type_mismatch');
  assert.equal(chain.proofAuthority, false);
  assert.equal(chain.nativePlaybackAuthority, false);
  assert.equal(chain.providerJsMutationAllowed, false);
  for (const privateValue of ['PRIVATE.example', 'Bearer', 'SECRET', 'https://']) {
    assert.equal(JSON.stringify(malformed.terminalTransportDiagnostics).includes(privateValue), false);
  }

  // The provider runtime may consume a signed HLS root twice before returning
  // rows to the app. Detect 2xx -> 403 on the exact in-memory URL, but persist
  // only a route-bound boolean pattern — never the signed URL/token.
  const oneShotLog = path.join(tmp, 'tv-one-shot-hls.log');
  const oneShotOutput = path.join(tmp, 'tv-one-shot-hls.json');
  fs.writeFileSync(oneShotLog, [
    ...common.slice(0, -1),
    `FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} request_type=movie route_mode=declared`,
    'D/PluginRuntime: Fetch result: 200 OK url=https://signed.example/master.m3u8?token=SECRET bodyLen=120 bodyPreview=#EXTM3U',
    'D/PluginRuntime: Fetch result: 403 Forbidden url=https://signed.example/master.m3u8?token=SECRET bodyLen=12 bodyPreview=forbidden',
    `FIELD_NATIVE_RESULT client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} request_type=movie route_mode=declared enabled=true duration_ms=24 count=0`,
    'FIELD_NATIVE_CORPUS_END client=tv fixture=sinners-2025 errors=0',
  ].join('\n') + '\n');
  const oneShotRun = spawnSync(process.execPath,
    [script, '--output', oneShotOutput, oneShotLog],
    { cwd: root, encoding: 'utf8',
      env: { ...process.env, NIAKVIO_BRAIN_NONBLOCKING: '1' } });
  assert.equal(oneShotRun.status, 0, oneShotRun.stderr + oneShotRun.stdout);
  const oneShot = JSON.parse(fs.readFileSync(oneShotOutput, 'utf8'));
  assert.equal(oneShot.prePlayerMediaRootTransitionObserved, 1);
  assert.equal(oneShot.prePlayerMediaRootTransitions.length, 1);
  assert.equal(oneShot.prePlayerFetchHostOutcomeObserved, 2);
  assert.equal(oneShot.prePlayerFetchHostOutcomes.length, 2);
  assert.deepEqual(
    oneShot.prePlayerFetchHostOutcomes.map((row) =>
      [row.kind, row.host, row.httpStatus]),
    [['hls', '', 200], ['hls', '', 403]],
  );
  const transition = oneShot.prePlayerMediaRootTransitions[0];
  assert.deepEqual(
    [transition.provider, transition.fixture, transition.requestType,
     transition.kind, transition.pattern, transition.phase],
    ['moviesdrive', 'sinners-2025', 'movie', 'hls',
     'same_media_root_2xx_then_403', 'provider-runtime-pre-player'],
  );
  assert.equal(transition.proofAuthority, false);
  assert.equal(transition.providerJsMutationAllowed, false);
  for (const secret of ['signed.example', 'SECRET', 'token=', 'https://']) {
    assert.equal(JSON.stringify(oneShot.prePlayerMediaRootTransitions).includes(secret), false);
    assert.equal(JSON.stringify(oneShot.prePlayerFetchHostOutcomes).includes(secret), false);
  }

  // A completed zero near the shared 25s JS deadline *after* a successful
  // HLS playlist is a causal routing clue, not proof of owner/playable media.
  // The root URL/token must only exist in the in-memory native log parser.
  const budgetHlsLog = path.join(tmp, 'tv-hls-near-budget.log');
  const budgetHlsOutput = path.join(tmp, 'tv-hls-near-budget.json');
  fs.writeFileSync(budgetHlsLog, [
    ...common.slice(0, -1),
    `FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} request_type=movie route_mode=declared`,
    'D/PluginRuntime: Fetch result: 200 OK url=https://signed.example/master.m3u8?token=NEVER_PERSIST bodyLen=120 bodyPreview=#EXTM3U',
    `FIELD_NATIVE_RESULT client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} request_type=movie route_mode=declared enabled=true duration_ms=25477 count=0`,
    'FIELD_NATIVE_CORPUS_END client=tv fixture=sinners-2025 errors=0',
  ].join('\n') + '\n');
  const budgetRun = spawnSync(process.execPath,
    [script, '--output', budgetHlsOutput, budgetHlsLog],
    { cwd: root, encoding: 'utf8',
      env: { ...process.env, NIAKVIO_BRAIN_NONBLOCKING: '1' } });
  assert.equal(budgetRun.status, 0, budgetRun.stderr + budgetRun.stdout);
  const budgetRows = JSON.parse(fs.readFileSync(budgetHlsOutput, 'utf8'));
  assert.equal(budgetRows.prePlayerMediaRootTransitionObserved, 1);
  const budgetRow = budgetRows.prePlayerMediaRootTransitions[0];
  assert.deepEqual([budgetRow.provider, budgetRow.fixture, budgetRow.requestType,
    budgetRow.kind, budgetRow.pattern, budgetRow.phase],
  ['moviesdrive', 'sinners-2025', 'movie', 'hls',
    'hls_playlist_2xx_near_25s_zero_preplayer', 'provider-runtime-pre-player']);
  assert.equal(budgetRow.proofAuthority, false);
  assert.equal(budgetRow.publicationAuthority, false);
  assert.equal(budgetRow.nativePlaybackAuthority, false);
  assert.equal(budgetRow.providerJsMutationAllowed, false);
  for (const secret of ['signed.example', 'NEVER_PERSIST', 'token=', 'https://']) {
    assert.equal(JSON.stringify(budgetRows.prePlayerMediaRootTransitions).includes(secret), false);
  }
  // A fast zero, an actual stream, or a failed playlist must NOT trigger this
  // near-budget signal, preventing mere status/URL promotion.
  for (const [suffix, duration, count, httpStatus] of [
    ['fast-zero', 500, 0, 200],
    ['near-positive', 25477, 1, 200],
    ['near-failed-hls', 25477, 0, 403],
  ]) {
    const variantLog = path.join(tmp, 'tv-hls-' + suffix + '.log');
    const variantOutput = path.join(tmp, 'tv-hls-' + suffix + '.json');
    fs.writeFileSync(variantLog, [
      ...common.slice(0, -1),
      `FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} request_type=movie route_mode=declared`,
      `D/PluginRuntime: Fetch result: ${httpStatus} url=https://signed.example/master.m3u8?token=SECRET bodyLen=0`,
      `FIELD_NATIVE_RESULT client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} request_type=movie route_mode=declared enabled=true duration_ms=${duration} count=${count}`,
      'FIELD_NATIVE_CORPUS_END client=tv fixture=sinners-2025 errors=0',
    ].join('\n') + '\n');
    const run = spawnSync(process.execPath, [script, '--output', variantOutput, variantLog],
      { cwd: root, encoding: 'utf8',
        env: { ...process.env, NIAKVIO_BRAIN_NONBLOCKING: '1' } });
    assert.equal(run.status, 0, suffix + ': ' + run.stderr + run.stdout);
    assert.equal(JSON.parse(fs.readFileSync(variantOutput, 'utf8'))
      .prePlayerMediaRootTransitions.length, 0, suffix);
  }

  const incomplete = path.join(tmp, 'incomplete.log');
  const incompleteOutput = path.join(tmp, 'incomplete.json');
  fs.writeFileSync(incomplete, [
    'FIELD_NATIVE_CORPUS_BEGIN client=tv fixture=sinners-2025 providers=1',
    `FIELD_NATIVE_PLAYER client=tv fixture=sinners-2025 provider64=${b64('MOVIESDRIVE')} request_type=movie index=0 state=error engine=media3 http_status=403 failure_stage=http_access`,
  ].join('\n') + '\n');
  const refused = spawnSync(process.execPath, [script, '--output', incompleteOutput, incomplete], { cwd: root, encoding: 'utf8' });
  assert.equal(refused.status, 2, refused.stderr + refused.stdout);
  const refusedData = JSON.parse(fs.readFileSync(incompleteOutput, 'utf8'));
  assert.equal(refusedData.evidenceComplete, false);
  assert.equal(refusedData.policy.learningAllowed, false);
  assert.equal(refusedData.policy.repairPlanningAllowed, false);
  assert.deepEqual(refusedData.plans, []);
  assert.ok(refusedData.evidenceProblems.length > 0);
  assert.match(refused.stdout, /FIELD_NATIVE_READER_BRAIN_EVIDENCE_INCOMPLETE/);
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}
console.log('targeted native reader Brain diagnosis tests passed');