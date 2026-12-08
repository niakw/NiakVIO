#!/usr/bin/env node
'use strict';
const assert = require('node:assert/strict');
const {
  readerFailureClass,
  readerFailureDomain,
  providerMutationEligible,
  readerSignature,
  isReaderFailure,
} = require('../scripts/native_player_diagnostics.cjs');

assert.equal(readerFailureClass({ state: 'ready' }), 'healthy');
assert.equal(readerFailureClass({ state: 'ended' }), 'healthy');
assert.equal(readerFailureClass({ client: 'tv', state: 'ready', videoWidth: 0, videoHeight: 0 }), 'playback_video_format_unverified');
assert.equal(readerFailureClass({ client: 'tv', state: 'ended', videoWidth: 1920, videoHeight: 0 }), 'playback_video_format_unverified');
assert.equal(readerFailureClass({ client: 'tv', state: 'ready', videoWidth: 1280, videoHeight: 720 }), 'healthy');
assert.equal(readerFailureClass({ client: 'tv', state: 'ready', videoWidth: 1280, videoHeight: 720, httpStatus: 403 }), 'playback_http_access');
assert.equal(readerFailureClass({ client: 'tv', state: 'ready', videoWidth: 1280, videoHeight: 720, failureStage: 'decoder' }), 'playback_decoder');

assert.equal(readerFailureClass({ client: 'tv', state: 'ready' }), 'playback_video_format_unverified');
assert.equal(readerFailureDomain({ client: 'tv', state: 'ready', videoWidth: 0, videoHeight: 0 }), 'unresolved_media');
assert.equal(providerMutationEligible({ client: 'tv', state: 'ready', videoWidth: 0, videoHeight: 0 }), false);
assert.equal(isReaderFailure({ client: 'tv', state: 'ready', videoWidth: 0, videoHeight: 0 }), true);
assert.equal(isReaderFailure({ client: 'tv', state: 'ready', videoWidth: 1920, videoHeight: 1080 }), false);
assert.equal(readerFailureClass({ state: 'short_media', failureStage: 'duration_identity' }), 'short_media');
assert.equal(readerFailureClass({ state: 'error', failureStage: 'http_access', httpStatus: 403 }), 'playback_http_access');
assert.equal(readerFailureClass({ state: 'error', httpStatus: 404 }), 'playback_http_gone');
assert.equal(readerFailureClass({ state: 'error', httpStatus: 429 }), 'playback_rate_limited');
assert.equal(readerFailureClass({ state: 'timeout' }), 'playback_timeout');
const tvUnattributed = {
  client: 'tv', state: 'timeout', failureStage: 'timeout',
  errorCode: 'READER_TIMEOUT', httpStatus: 0, loadBytes: 0,
  videoWidth: 0, videoHeight: 0, mediaDataType: -1,
};
assert.equal(readerFailureClass(tvUnattributed), 'playback_telemetry_unresolved');
assert.equal(readerFailureDomain(tvUnattributed), 'unresolved_media');
assert.equal(providerMutationEligible(tvUnattributed), false);
assert.equal(isReaderFailure(tvUnattributed), true);
assert.equal(readerFailureClass({ ...tvUnattributed, loadBytes: 2048 }), 'playback_timeout');
assert.equal(readerFailureClass({ ...tvUnattributed, client: 'mobile' }), 'playback_timeout');
assert.equal(readerFailureClass({ ...tvUnattributed, errorCode: 'ERROR_CODE_IO_NETWORK_CONNECTION_TIMEOUT' }), 'playback_timeout');
assert.equal(readerFailureClass({ state: 'error', failureStage: 'parser' }), 'playback_parser');
const tvVisibleParser = {
  client: 'tv', state: 'error', failureStage: 'parser',
  errorClass: 'NuvioTVVisiblePlayerError',
  errorCode: 'ERROR_CODE_PARSING_MANIFEST_MALFORMED',
};
assert.equal(readerFailureClass(tvVisibleParser), 'playback_parser');
assert.equal(readerFailureDomain(tvVisibleParser), 'unresolved_media');
assert.equal(providerMutationEligible(tvVisibleParser), false);
assert.equal(readerFailureDomain({ ...tvVisibleParser, errorClass: 'PlayerRuntimeController' }), 'provider_stream');
assert.equal(readerFailureClass({ state: 'error', failureStage: 'decoder' }), 'playback_decoder');
assert.equal(isReaderFailure({ state: 'ready' }), false);
assert.equal(isReaderFailure({ state: 'error', httpStatus: 403 }), true);

assert.equal(readerFailureDomain({ state: 'error', failureStage: 'http_access', httpStatus: 403 }), 'provider_stream');
assert.equal(providerMutationEligible({ state: 'error', failureStage: 'parser' }), true);
assert.equal(readerFailureDomain({ state: 'error', failureStage: 'decoder' }), 'client_runtime');
assert.equal(providerMutationEligible({ state: 'error', failureStage: 'decoder' }), false);
assert.equal(readerFailureDomain({
  state: 'error',
  failureStage: 'player',
  exceptionChain: 'Unable_to_make_field_transient_volatile_java.awt.peer.ComponentPeer_java.awt.Component.peer_accessible:_module_java.desktop_does_not_"opens_java.awt"_to_unnamed',
}), 'client_runtime');
assert.equal(providerMutationEligible({
  state: 'error',
  failureStage: 'http_access',
  httpStatus: 403,
  exceptionChain: 'java.lang.reflect.InaccessibleObjectException module java.desktop does not "opens java.awt"',
}), false);

const legacySignature = readerSignature({ state: 'error', failureStage: 'http_access', httpStatus: 403, errorCode: 'ERROR_CODE_IO_BAD_HTTP_STATUS', host: 'zipdisk.example' });
assert.equal(legacySignature, 'playback_http_access:403:ERROR_CODE_IO_BAD_HTTP_STATUS:zipdisk.example');
const tvSignature = readerSignature({ state: 'error', failureStage: 'http_access', httpStatus: 403, errorCode: 'ERROR_CODE_IO_BAD_HTTP_STATUS', host: 'zipdisk.example', requestType: 'tv' });
const animeSignature = readerSignature({ state: 'error', failureStage: 'http_access', httpStatus: 403, errorCode: 'ERROR_CODE_IO_BAD_HTTP_STATUS', host: 'zipdisk.example', requestType: 'anime' });
assert.equal(tvSignature, 'tv:playback_http_access:403:ERROR_CODE_IO_BAD_HTTP_STATUS:zipdisk.example');
assert.equal(animeSignature, 'anime:playback_http_access:403:ERROR_CODE_IO_BAD_HTTP_STATUS:zipdisk.example');
assert.notEqual(tvSignature, animeSignature);

// Actual sanitized NuvioTV French-Manga/Sword Art Online S1E1 case from 48063514670:
// observed player duration=6048.042s, expected episode=24m. Old generated
// Kotlin reported READY; new runtime codegen must emit duration_conflict.
const overlongTv = {
  client: 'tv', requestType: 'anime', state: 'duration_conflict',
  failureStage: 'duration_identity_upper', durationSeconds: 6048.042,
  videoWidth: 864, videoHeight: 488, httpStatus: 0,
};
assert.equal(readerFailureClass(overlongTv), 'playback_duration_identity_unverified');
assert.equal(readerFailureDomain(overlongTv), 'unresolved_media');
assert.equal(providerMutationEligible(overlongTv), false);
assert.equal(isReaderFailure(overlongTv), true);
assert.equal(readerFailureClass({ ...overlongTv, client: 'mobile' }), 'playback_duration_identity_unverified');
assert.equal(readerFailureClass({ ...overlongTv, state: 'ready' }), 'playback_duration_identity_unverified');
assert.equal(readerFailureClass({ ...overlongTv, state: 'ready', failureStage: 'none', durationSeconds: 1440 }), 'healthy');

const unrelatedTransportReady = {
  client:'tv',requestType:'anime',state:'ready',failureStage:'none',
  videoWidth:864,videoHeight:488,durationSeconds:1440,
  independentTransportConflict:true,
};
assert.equal(readerFailureClass(unrelatedTransportReady),'playback_independent_transport_conflict');
assert.equal(readerFailureDomain(unrelatedTransportReady),'unresolved_media');
assert.equal(providerMutationEligible(unrelatedTransportReady),false);
assert.equal(isReaderFailure(unrelatedTransportReady),true);
assert.equal(readerFailureClass({...unrelatedTransportReady,independentTransportConflict:false}),'healthy');
console.log('native player diagnostics taxonomy tests passed');
