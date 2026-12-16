#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import { createRequire } from 'node:module';
import { BRAIN_CONTROL_PLANE_VERSION, planRepair } from '../src/repair-brain.mjs';
import { classifySystemicExtraction, extractionExecutionKey } from '../src/runtime-systemic.mjs';
import { collectNativeProofDebts } from '../src/native-proof-debt.mjs';

const require = createRequire(import.meta.url);
const {
  readerFailureClass,
  readerFailureDomain,
  providerMutationEligible,
  readerSignature,
  isReaderFailure,
} = require('../../scripts/native_player_diagnostics.cjs');
const { assessNativeEvidence } = require('../../scripts/native_evidence_completeness.cjs');

const args = process.argv.slice(2);
const outputIndex = args.indexOf('--output');
const outputPath = outputIndex >= 0 && args[outputIndex + 1]
  ? path.resolve(args[outputIndex + 1])
  : path.resolve('targeted-reader-brain.json');
const clientShaIndex = args.indexOf('--official-client-sha');
const clientShaValue = clientShaIndex >= 0 ? args[clientShaIndex + 1] : '';
if (clientShaIndex >= 0 && !/^[0-9a-f]{40}$/.test(String(clientShaValue || ''))) {
  throw new Error('official native client SHA must be a complete lower-case commit hash');
}
const officialClientSha = clientShaIndex >= 0 ? clientShaValue : '';
const logPaths = args.filter((value, index) => (
  index !== outputIndex && index !== outputIndex + 1 && value !== '--output'
  && (clientShaIndex < 0 || (index !== clientShaIndex && index !== clientShaIndex + 1))
  && value !== '--official-client-sha'
)).map((value) => path.resolve(value));
const nonblockingSmoke = process.env.NIAKVIO_BRAIN_NONBLOCKING === '1';
const RUNTIME_ERROR_SENTINEL = '__NIAKVIO_RUNTIME_ERROR__';

function decode(value) {
  if (!value) return '';
  let text = String(value).replace(/-/g, '+').replace(/_/g, '/');
  while (text.length % 4) text += '=';
  try { return Buffer.from(text, 'base64').toString('utf8'); } catch { return ''; }
}
function fields(line) {
  const out = {};
  const re = /([A-Za-z0-9_]+)=([^\s]+)/g;
  let match;
  while ((match = re.exec(line)) !== null) out[match[1]] = match[2];
  return out;
}
function safeText(value, max = 420) {
  return String(value || '')
    .replace(/https?:\/\/\S+/gi, '<url>')
    .replace(/(?:(?:authorization|cookie|token|secret)\s*[:=]\s*)\S+/gi, 'credential=<redacted>')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, max);
}
function providerLoadFailureClass(reason) {
  const value = String(reason || '').trim().toLowerCase();
  if (value === 'missing_after_repository_install') return 'provider_repository_load_missing';
  if (value === 'metadata_mismatch' || value === 'metadata_or_code_mismatch') return 'provider_repository_metadata_mismatch';
  return 'provider_repository_load_error';
}
function providerLoadRepair(issue) {
  if (issue.failureClass === 'provider_repository_transport_dns_correlated') {
    return {
      layer: 'repository_transport',
      providerJsMutationAllowed: false,
      coreOrManifestProposalAllowed: false,
      transportEvidence: 'same_fixture_same_host_dns_error_on_separate_asset',
      attribution: 'correlated_not_proven',
      actions: [
        'do not mutate provider JS, Core parser or manifest from a repository transport symptom',
        'recheck exact SHA-pinned HTTPS manifest DNS/TLS from the official device',
        'separate external repository availability from provider media extraction',
        'repeat official repository installation before recording any provider result',
      ],
    };
  }
  if (issue.failureClass === 'provider_repository_load_missing') {
    return {
      layer: 'repository',
      providerJsMutationAllowed: false,
      coreOrManifestProposalAllowed: true,
      actions: [
        'verify the provider filename is reachable from the exact pinned manifest SHA',
        'compare the official client platform filter and provider id reconstruction',
        'verify Nuvio downloaded and cached the provider code',
        'repair repository/Core loading before touching provider JS',
        're-run the same official repository installation on the affected device',
      ],
    };
  }
  if (issue.failureClass === 'provider_repository_metadata_mismatch') {
    return {
      layer: 'manifest_contract',
      providerJsMutationAllowed: false,
      coreOrManifestProposalAllowed: true,
      actions: [
        'diff canonical manifest enabled/types against the model reconstructed by Nuvio',
        'inspect manifest parser normalization and cached provider reconstruction',
        'repair manifest/Core adapter semantics instead of provider stream logic',
        're-run cross-device repository loading before publication',
      ],
    };
  }
  return {
    layer: 'repository',
    providerJsMutationAllowed: false,
    coreOrManifestProposalAllowed: true,
    actions: [
      'inspect the first observed repository/provider loading failure',
      'verify manifest download, provider download and cache reconstruction independently',
      'repair the loading layer before provider JS mutation',
      're-run official repository loading on the same device',
    ],
  };
}
function routeKey(row) {
  return `${String(row.provider || '').toLowerCase()}\u0000${row.requestType}\u0000${row.fixture}`;
}
function extractionSignature(row) {
  return `${row.requestType}:media_extraction_gap:${String(row.provider || '').toLowerCase()}:${row.fixture}`;
}
function runtimeExecutionKey(row) {
  return [
    String(row.client || 'unknown').trim().toLowerCase(),
    String(row.fixture || 'unknown'),
    String(row.provider || '').trim().toLowerCase(),
    String(row.requestType || 'unknown').trim().toLowerCase(),
  ].join('\u0000');
}

function mediaProbeKey(row) {
  return [
    Number.isInteger(Number(row.sourceLogIndex)) ? Number(row.sourceLogIndex) : -1,
    String(row.client || 'unknown').trim().toLowerCase(),
    String(row.fixture || 'unknown').trim().toLowerCase(),
    String(row.provider || '').trim().toLowerCase(),
    String(row.requestType || 'unknown').trim().toLowerCase(),
    Number(row.index || 0),
  ].join('\u0000');
}

const evidence = assessNativeEvidence(logPaths);
const readerRows = [];
const MEDIA3_TRACK_STATES=new Set([
  'observed','tracks_pending','view_missing','player_detached',
  'command_unavailable','bounds_exceeded','observer_exception','activity_missing',
]);
function media3BoundedCount(value) {
  const raw=String(value??'');
  return /^(?:0|[1-9][0-9]{0,2})$/.test(raw) && Number(raw)<=2048
    ? Number(raw) : -1;
}
function media3Languages(raw) {
  return decode(raw).split(',').filter(x=>/^[a-z]{2,3}$/.test(x) && x!=='und')
    .slice(0,32).join(',');
}

const resultRows = [];
const providerLoadObservations = [];
// Comparing hosts is process-local. Never persist endpoint, URL or manifest
// response bytes; only the bounded correlated-failure classification survives.
const repositoryLoadContexts = new Map();
// Native repository HTTP markers may omit fixture, unlike manager load markers.
// Correlate only within the same log file, client and manifest hostname.
const repositoryHttpByHost = new Map();
function repositoryHttpKey(index, client, host) {
  return [index, String(client || ''), String(host || '')].join('|');
}
function repositoryKey(index, f) {
  return [index, String(f.client || ''), String(f.fixture || '')].join('|');
}
function safeRepositoryHost(value) {
  const host = String(value || '').toLowerCase().replace(/\.$/, '');
  return /^(?=.{4,253}$)[a-z0-9](?:[a-z0-9.-]*[a-z0-9])$/.test(host) && host.includes('.') ? host : '';
}
const appSelectionObservations = [];
const quickJsDiagnostics = [];
const runtimeLogDiagnostics = [];
const quickJsPromiseControls = [];
const nativeExecutionDiagnostics = [];
const terminalTransportDiagnostics = [];
const prePlayerMediaRootTransitions = [];
const prePlayerFetchHostOutcomes = [];
// Network metadata is reduced to enum-only Core script response shape.
// Never persist source URL, signed query, page HTML or domain in this report.
const sourceScriptShapeDiagnostics = [];
// Keep a retry from consuming all slots before another provider is observed.
const sourceScriptShapeSeen = new Set();
const transportTopologyByMedia = new Map();
// A successful independently probed media-child HLS route may coexist with
// UNKNOWN source content identity. Preserve this reader-stage observation even
// when Node/TV signed URLs do not hash-match; never certify a title from it.
const nativeMediaReceiptByRoute = new Map();
const independentTransportConflictByMedia = new Map();
const identityJoinByScope = new Map();
// Exact source-log + native provider + fixture, not TMDB request metadata.
// Legacy strict join markers lacked request_type even though the official
// Android TV RESULT/ROW/PLAYER events reported the actual routed category.
const nativeRouteTypeByScope = new Map();
const nativeBuildBlockByScope = new Map();
// Diagnostic-only correlation between enriched and minimal Node executions.
// Neither URL similarity nor divergence is media/episode proof.
const nodeContextRelationByScope = new Map();
const NODE_CONTEXT_RELATIONS = new Set([
  'not_run','minimal_failed','invalid_comparison','empty_context',
  'overlap_observed','no_exact_overlap',
]);
// Evidence only: framebuffer similarity can expose suspicious content reuse,
// but is never a media identity oracle or an executable provider repair hint.
const visualReuseByPair = new Map();
const visualTemporalByScope = new Map();
const visualCrossCaptureByScope = new Map();
const NATIVE_VISUAL_TEMPORAL_STATES = new Set([
  'static_or_low_change','transition_into_visible_scene_unverified',
  'changing_visible_scene_candidate','visual_transition_unverified',
]);
const IDENTITY_JOIN_STAGES = new Set([
  'none','native_stream_not_observed','node_native_stream_hash_unmatched',
  'stream_identity_unverified','official_player_unverified','official_player_timeout',
  'terminal_transport_unverified','missing_sidecar',
  'missing_rotated_sidecar','conflicting_evidence','unclassified',
  'environment_blocked_gradle_dependency_http_429',
]);
function boundedIdentityJoinCount(value) {
  const str=String(value??'');
  if(!/^(?:0|[1-9][0-9]{0,2})$/.test(str))return null;
  const n=Number(str);
  return n<=256?n:null;
}
function identityJoinKey(sourceLogIndex,client,fixture,provider) {
  return [sourceLogIndex,String(client||'').toLowerCase(),String(fixture||'').toLowerCase(),
    String(provider||'').toLowerCase()].join('\u0000');
}
// This is category *observation*, never evidence of title/episode identity.
// Reject capability probes and conflicting exact official-client routes.
// The scope includes the log index, preventing cross-run inference.
function recordOfficialNativeRouteType(sourceLogIndex, f) {
  const client=String(f.client||'').trim().toLowerCase();
  const fixture=String(f.fixture||'').trim().toLowerCase();
  const mode=String(f.route_mode||'declared').trim().toLowerCase();
  const requestType=String(f.request_type||'').trim().toLowerCase();
  const provider64=String(f.provider64||'');
  if(client!=='tv'||mode!=='declared'||!['movie','tv','anime'].includes(requestType)
     || !/^[a-z0-9][a-z0-9-]{0,95}$/.test(fixture)
     || !/^[A-Za-z0-9+/_=-]{4,180}$/.test(provider64))return;
  const provider=decode(provider64).trim().toLowerCase();
  if(!/^[a-z0-9][a-z0-9_-]{0,95}$/.test(provider))return;
  const key=identityJoinKey(sourceLogIndex,client,fixture,provider);
  const old=nativeRouteTypeByScope.get(key);
  if(old===undefined && nativeRouteTypeByScope.size<512)
    nativeRouteTypeByScope.set(key,requestType);
  else if(old!==undefined && old!==requestType)
    nativeRouteTypeByScope.set(key,'conflicting_native_routes');
}
const TERMINAL_TRANSPORT_KINDS = new Set(['hls', 'dash', 'video', 'html', 'unknown']);
const TERMINAL_TRANSPORT_STATES = new Set(['dead', 'error']);

const PROMISE_CONTROL_STATUSES = new Set(['bridge_ok', 'promise_delivery_gap', 'baseline_failed']);
const QUICKJS_PHASES = new Set(['call', 'result', 'error', 'missing_export']);
const QUICKJS_ERROR_CATEGORIES = new Set([
  'none', 'reference_error', 'type_error', 'syntax_error', 'timeout',
  'network_error', 'http_error', 'unspecified_js_exception',
]);
const RUNTIME_LOG_PHASES = new Set([
  'async_fetch_error', 'fetch_error', 'execution_error', 'result_parse_error',
  'response_decode_error', 'fetch_status', 'compile_error',
]);
const RUNTIME_LOG_CATEGORIES = new Set([
  'none', 'tls_error', 'dns_error', 'timeout', 'connection_error',
  'http_error', 'runtime_error', 'unclassified_runtime_error',
]);
// Hint-only classifications emitted by the transient native console sanitizer.
// They do not prove which provider initiated the request or any valid media.
const RUNTIME_RESOURCE_HINTS = new Set([
  'unknown', 'hls_manifest', 'dash_manifest', 'episode_script',
  'javascript_asset', 'search_path_hint', 'episode_path_hint',
  'player_path_hint', 'tmdb_metadata', 'tmdb_episode', 'tmdb_other',
]);
const RUNTIME_SHAPE_HINTS = new Set([
  'unknown', 'empty_body', 'hls_prefix', 'xml_prefix', 'html_prefix',
  'json_object_prefix', 'json_array_prefix', 'javascript_prefix',
]);
const APP_SELECTION_REASONS = new Set([
  'plugins_globally_disabled', 'scraper_disabled_locally',
  'unsupported_media_type', 'not_selected_by_app',
]);
const runtimeSentinelByKey = new Map();
for (const [sourceLogIndex, file] of logPaths.entries()) {
  if (!fs.existsSync(file)) continue;
  // Raw signed URLs exist only in this process-local map. The emitted report
  // retains no URL/host/token, only a route-bound transition classification.
  let activeProviderRoute = null;
  // Older sanitizer emitted call mediaType and returned count in separate
  // records, dropping request_type on the result. Reconstruct only from the
  // immediately previous *observed call for this exact client/fixture/provider*
  // in the same source file, never from title or global provider defaults.
  const pendingQuickJsCalls = new Map();
  // Ephemeral, route-scoped fact: a native provider received an HLS playlist
  // before returning zero. Never export the signed URL or infer the owner here.
  let hlsPlaylist2xxDuringRoute = false;
  let prePlayerFetchSequence = 0;
  const mediaRootStatuses = new Map();
  for (const raw of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    const nodeContextAt = raw.indexOf('FIELD_NATIVE_NODE_CONTEXT_DIFF ');
    if (nodeContextAt >= 0) {
      const n = fields(raw.slice(nodeContextAt).trim());
      const provider = String(n.provider || '').trim().toLowerCase();
      const fixture = String(n.fixture || '').trim().toLowerCase();
      const relation = String(n.relation || '').trim();
      const rawOverlap = String(n.exact_url_overlap || '');
      // Legacy log markers may not carry this new bounded counter.
      const rawOriginPath = String(n.origin_path_overlap ?? 'unavailable');
      const countPairPresent = Object.prototype.hasOwnProperty.call(n,'node_enriched_streams')
        || Object.prototype.hasOwnProperty.call(n,'node_minimal_streams');
      const enrichedCount = boundedIdentityJoinCount(n.node_enriched_streams);
      const minimalCount = boundedIdentityJoinCount(n.node_minimal_streams);
      const overlap = rawOverlap === 'unavailable' ? null
        : boundedIdentityJoinCount(rawOverlap);
      const originPathOverlap = rawOriginPath === 'unavailable' ? null
        : boundedIdentityJoinCount(rawOriginPath);
      const validCountForRelation = relation === 'overlap_observed'
        ? overlap !== null && overlap > 0 && overlap <= 40
        : relation === 'no_exact_overlap' || relation === 'empty_context'
          ? overlap === 0
          : overlap === null && rawOverlap === 'unavailable';
      // Count facts are advisory and bounded; older marker generations without
      // count fields remain valid but can never infer a context-specific cause.
      const countsValid = !countPairPresent || (
        (relation==='overlap_observed'||relation==='no_exact_overlap'||relation==='empty_context')
          ? enrichedCount!==null && minimalCount!==null
            && enrichedCount<=40 && minimalCount<=40
            && (relation==='empty_context'
                ? enrichedCount===0 || minimalCount===0
                : enrichedCount>0 && minimalCount>0)
            && overlap!==null && overlap<=Math.min(enrichedCount,minimalCount)
          : n.node_enriched_streams==='unavailable'
            && n.node_minimal_streams==='unavailable'
      );
      // Origin and path cannot prove work identity: query fields may
      // encode a different season/episode even when the path is unchanged.
      const originPathValid = rawOriginPath === 'unavailable'
        ? originPathOverlap === null
        : countPairPresent && originPathOverlap !== null && overlap !== null
          && enrichedCount !== null && minimalCount !== null
          // Different query URLs may share one origin+path, so the path
          // overlap is not necessarily >= exact URL overlap.
          && (overlap === 0 || originPathOverlap > 0)
          && originPathOverlap <= Math.min(enrichedCount,minimalCount);
      if (n.client === 'tv' && /^[a-z0-9][a-z0-9_-]{0,95}$/.test(provider)
          && /^[a-z0-9][a-z0-9-]{0,95}$/.test(fixture)
          && NODE_CONTEXT_RELATIONS.has(relation) && validCountForRelation
          && countsValid && originPathValid
          && n.proof_authority === 'false'
          && n.publication_authority === 'false'
          && n.provider_mutation_allowed === 'false'
          && n.raw_address_retained === 'false') {
        const key = identityJoinKey(sourceLogIndex,'tv',fixture,provider);
        const row = {
          client:'tv', fixture, provider, relation, exactUrlOverlap:overlap,
          originPathOverlap,
          enrichedCount:countPairPresent?enrichedCount:null,
          minimalCount:countPairPresent?minimalCount:null,
          diagnosticOnly:true, failureDomain:'cross_runtime_evidence',
          providerJsMutationAllowed:false, nativePlaybackAuthority:false,
          proofAuthority:false, publicationAuthority:false,
          rawAddressRetained:false,
        };
        const before = nodeContextRelationByScope.get(key);
        if (!before && nodeContextRelationByScope.size < 512) {
          nodeContextRelationByScope.set(key,row);
        } else if (before && JSON.stringify(before) !== JSON.stringify(row)) {
          nodeContextRelationByScope.set(key,{...row,relation:'conflicting_context_evidence',
            exactUrlOverlap:null,originPathOverlap:null});
        }
      }
    }
    // A compiler classpath HTTP 429 before PluginManager is an infra stop,
    // never a stream or a provider JS mutation opportunity.
    const buildAt=raw.indexOf('FIELD_NATIVE_BUILD_BLOCK ');
    if(buildAt>=0) {
      const f=fields(raw.slice(buildAt).trim());
      const provider=String(f.provider||'').trim().toLowerCase();
      const fixture=String(f.fixture||'').trim().toLowerCase();
      if(f.client==='tv'&&/^[a-z0-9][a-z0-9_-]{0,95}$/.test(provider)
          &&/^[a-z0-9][a-z0-9-]{0,95}$/.test(fixture)
          &&f.phase==='gradle_dependency_resolution'
          &&f.cause==='gradle_dependency_http_429'
          &&f.provider_executed==='false'&&f.source==='actual_gradle_task'
          &&f.proof_authority==='false'&&f.publication_authority==='false'
          &&f.provider_mutation_allowed==='false'
          &&f.raw_address_retained==='false') {
        const key=identityJoinKey(sourceLogIndex,'tv',fixture,provider);
        const row={client:'tv',fixture,provider,
          phase:'gradle_dependency_resolution',
          cause:'gradle_dependency_http_429',
          providerExecuted:false,diagnosticOnly:true,
          providerJsMutationAllowed:false,nativePlaybackAuthority:false,
          proofAuthority:false,publicationAuthority:false,
          rawAddressRetained:false};
        // Duplicated/conflicting independent records do not create evidence.
        if(!nativeBuildBlockByScope.has(key)&&nativeBuildBlockByScope.size<512)
          nativeBuildBlockByScope.set(key,row);
        else nativeBuildBlockByScope.set(key,null);
      }
    }
    const identityAt=raw.indexOf('FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN ');
    if(identityAt>=0) {
      const f=fields(raw.slice(identityAt).trim());
      const client=String(f.client||'tv').trim().toLowerCase();
      const provider=String(f.provider||'').trim().toLowerCase();
      const fixture=String(f.fixture||'').trim().toLowerCase();
      if(client==='tv'
          && /^[a-z0-9][a-z0-9_-]{0,95}$/.test(provider)
          && /^[a-z0-9][a-z0-9-]{0,95}$/.test(fixture)
          && ['true','false'].includes(f.complete)) {
        const rawStage=String(f.blocking_stage||f.reason||'unclassified');
        const blockingStage=IDENTITY_JOIN_STAGES.has(rawStage)?rawStage:'unclassified';
        const observation={
          sourceLogIndex,client,provider,fixture,
          requestType:['movie','tv','anime'].includes(f.request_type)?f.request_type:'unknown',
          complete:f.complete==='true'&&f.exact_provider_bytes==='true'
            &&f.exact_stream_join==='true'&&f.transport_verified==='true',
          blockingStage,
          hashCorrelations:boundedIdentityJoinCount(f.hash_correlations),
          identityUnknownHashCorrelations:boundedIdentityJoinCount(f.identity_unknown_hash_correlations),
          nodeSourceIdentityMatches:boundedIdentityJoinCount(f.node_source_identity_matches),
          nodeSourceIdentityUnknown:boundedIdentityJoinCount(f.node_source_identity_unknown),
          nodeSourceIdentityConflicts:boundedIdentityJoinCount(f.node_source_identity_conflicts),
          identityConflictHashCorrelations:boundedIdentityJoinCount(f.identity_conflict_hash_correlations),
          healthyPlayerHashCorrelations:boundedIdentityJoinCount(f.healthy_player_hash_correlations),
          hlsChainHashCorrelations:boundedIdentityJoinCount(f.hls_chain_hash_correlations),
          direct2xxHashCorrelations:boundedIdentityJoinCount(f.direct_2xx_hash_correlations),
          diagnosticOnly:true,publicationAuthority:false,providerJsMutationAllowed:false,
          rawAddressRetained:false,
        };
        const key=identityJoinKey(sourceLogIndex,client,fixture,provider);
        const previous=identityJoinByScope.get(key);
        if(previous&&JSON.stringify(previous)!==JSON.stringify(observation)){
          identityJoinByScope.set(key,{...previous,complete:false,
            blockingStage:'conflicting_evidence',diagnosticOnly:true,
            publicationAuthority:false,providerJsMutationAllowed:false});
        }else if(!previous&&identityJoinByScope.size<512){
          identityJoinByScope.set(key,observation);
        }
      }
    }
    const temporalAt=raw.indexOf('FIELD_NATIVE_VISUAL_TEMPORAL ');
    if(temporalAt>=0) {
      const t=fields(raw.slice(temporalAt).trim());
      const provider=String(t.provider||'').trim().toLowerCase();
      const fixture=String(t.fixture||'').trim().toLowerCase();
      const rawFraction=String(t.changed_fraction||'');
      const rawMean=String(t.mean_delta||'');
      if(/^[a-z0-9][a-z0-9_-]{0,95}$/.test(provider)
          &&/^[a-z0-9][a-z0-9-]{0,95}$/.test(fixture)
          &&NATIVE_VISUAL_TEMPORAL_STATES.has(t.state)
          &&t.in_player_frames==='2'
          &&/^(?:0|1)(?:\.[0-9]{1,4})?$/.test(rawFraction)
          &&Number(rawFraction)>=0&&Number(rawFraction)<=1
          &&/^(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,2})?$/.test(rawMean)
          &&Number(rawMean)>=0&&Number(rawMean)<=255
          &&t.proof_authority==='false'
          &&t.publication_authority==='false'
          &&t.provider_mutation_allowed==='false'
          &&t.raw_address_retained==='false') {
        const key=identityJoinKey(sourceLogIndex,'tv',fixture,provider);
        const row={
          client:'tv',provider,fixture,temporalState:t.state,inPlayerFrames:2,
          changedFraction:Number(rawFraction),meanDelta:Number(rawMean),
          diagnosticOnly:true,providerJsMutationAllowed:false,
          proofAuthority:false,nativePlaybackAuthority:false,
          publicationAuthority:false,rawAddressRetained:false,
        };
        const before=visualTemporalByScope.get(key);
        if(!before&&visualTemporalByScope.size<512)
          visualTemporalByScope.set(key,row);
        else if(before&&JSON.stringify(before)!==JSON.stringify(row))
          visualTemporalByScope.set(key,{...row,temporalState:'conflicting_visual_temporal_evidence'});
      }
    }
    const crossAt=raw.indexOf('FIELD_NATIVE_VISUAL_CROSS_CAPTURE ');
    if(crossAt>=0) {
      const t=fields(raw.slice(crossAt).trim());
      const provider=String(t.provider||'').trim().toLowerCase();
      const fixture=String(t.fixture||'').trim().toLowerCase();
      const rawFraction=String(t.changed_fraction||'');
      const rawMean=String(t.mean_delta||'');
      if(/^[a-z0-9][a-z0-9_-]{0,95}$/.test(provider)
          &&/^[a-z0-9][a-z0-9-]{0,95}$/.test(fixture)
          &&t.state==='cross_capture_visible_change_candidate'
          &&t.sources==='official_live_and_video_surface'
          &&/^(?:0|1)(?:\.[0-9]{1,4})?$/.test(rawFraction)
          &&Number(rawFraction)>=.15&&Number(rawFraction)<=1
          &&/^(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,2})?$/.test(rawMean)
          &&Number(rawMean)>=8&&Number(rawMean)<=255
          &&t.media_decode_authority==='false'
          &&t.content_identity_authority==='false'
          &&t.proof_authority==='false'
          &&t.publication_authority==='false'
          &&t.provider_mutation_allowed==='false'
          &&t.raw_address_retained==='false') {
        const key=identityJoinKey(sourceLogIndex,'tv',fixture,provider);
        const row={
          client:'tv',provider,fixture,
          state:'cross_capture_visible_change_candidate',
          changedFraction:Number(rawFraction),meanDelta:Number(rawMean),
          diagnosticOnly:true,providerJsMutationAllowed:false,
          proofAuthority:false,nativePlaybackAuthority:false,
          contentIdentityAuthority:false,publicationAuthority:false,
          rawAddressRetained:false,
        };
        const before=visualCrossCaptureByScope.get(key);
        if(!before&&visualCrossCaptureByScope.size<512)
          visualCrossCaptureByScope.set(key,row);
        else if(before&&JSON.stringify(before)!==JSON.stringify(row))
          visualCrossCaptureByScope.set(key,{
            ...row,state:'conflicting_visual_cross_capture_evidence',
          });
      }
    }
    const visualAt = raw.indexOf('FIELD_NATIVE_VISUAL_REUSE_SUSPECT ');
    if (visualAt >= 0) {
      const v = fields(raw.slice(visualAt).trim());
      const provider = String(v.provider || '').trim().toLowerCase();
      const fixtureA = String(v.fixture_a || '').trim().toLowerCase();
      const fixtureB = String(v.fixture_b || '').trim().toLowerCase();
      const wholeRaw = String(v.whole_similarity || '');
      const activeRaw = String(v.active_similarity || '');
      if (/^[a-z0-9][a-z0-9_-]{0,80}$/.test(provider)
          && /^[a-z0-9][a-z0-9-]{0,80}$/.test(fixtureA)
          && /^[a-z0-9][a-z0-9-]{0,80}$/.test(fixtureB)
          && fixtureA !== fixtureB
          && /^(?:0|1)(?:\.[0-9]{1,4})?$/.test(wholeRaw)
          && /^(?:0|1)(?:\.[0-9]{1,4})?$/.test(activeRaw)
          && Number(wholeRaw) >= 0.97 && Number(wholeRaw) <= 1
          && Number(activeRaw) >= 0.7 && Number(activeRaw) <= 1
          && v.duration_equal === 'true' && v.proof_authority === 'false') {
        const pair = [fixtureA, fixtureB].sort();
        const key = [provider, ...pair].join('\u0000');
        const observation = {
          client: 'tv', provider, fixtureA: pair[0], fixtureB: pair[1],
          state: 'suspected_cross_work_visual_reuse',
          wholeSimilarity: Number(wholeRaw), activeColorSimilarity: Number(activeRaw),
          matchingReportedDuration: true, diagnosticOnly: true,
          failureDomain: 'content_identity_unverified',
          providerJsMutationAllowed: false, proofAuthority: false,
          publicationAuthority: false, nativePlaybackAuthority: false,
          rawAddressRetained: false,
        };
        const previous = visualReuseByPair.get(key);
        if (!previous && visualReuseByPair.size < 256) {
          visualReuseByPair.set(key, observation);
        } else if (previous && JSON.stringify(previous) !== JSON.stringify(observation)) {
          visualReuseByPair.set(key, {
            ...observation, state: 'conflicting_visual_observations',
            diagnosticOnly: true, providerJsMutationAllowed: false,
            proofAuthority: false, publicationAuthority: false,
          });
        }
      }
    }
    const beginAt = raw.indexOf('FIELD_NATIVE_PROVIDER_BEGIN ');
    if (beginAt >= 0) {
      const b = fields(raw.slice(beginAt).trim());
      const provider = decode(b.provider64).trim().toLowerCase();
      const fixture = String(b.fixture || '').trim().toLowerCase();
      const requestType = String(b.request_type || '').trim().toLowerCase();
      hlsPlaylist2xxDuringRoute = false;
      prePlayerFetchSequence = 0;
      activeProviderRoute = (
        b.client === 'tv'
        && /^[a-z0-9][a-z0-9_-]{0,95}$/.test(provider)
        && /^[a-z0-9][a-z0-9-]{0,95}$/.test(fixture)
        && ['movie', 'tv', 'anime'].includes(requestType)
      ) ? {client: 'tv', provider, fixture, requestType} : null;
    }

    if (activeProviderRoute) {
      // Preserve the HTTP reason phrase emitted by official PluginRuntime (200 OK / 403 Forbidden).
      // Former code only parsed status+url and silently lost real native causal evidence.
      const match = /Fetch result:\s*([0-9]{3})(?:\s+[A-Za-z-]+){0,3}\s+url=(\S+)/.exec(raw);
      if (match) {
        const status = Number(match[1]);
        const url = String(match[2] || '');
        prePlayerFetchSequence += 1;
        let parsedUrl = null;
        try {
          parsedUrl = new URL(url);
        } catch (_) {
          parsedUrl = null;
        }
        if (parsedUrl && Number.isInteger(status) && status >= 200 && status <= 599) {
          const rawHost = String(parsedUrl.hostname || '').trim().toLowerCase();
          const pathname = String(parsedUrl.pathname || '/');
          // A 200 from an expected provider data script can be an HTML
          // shell/challenge. Distinguish response shape from HTTP success
          // without calling it WAF, incorrect episode or playable video.
          if (/\/(?:episodes?|sources?|players?)\.js$/i.test(pathname)
              && sourceScriptShapeDiagnostics.length < 96) {
            const htmlAt200 = status >= 200 && status < 300
              && /\bbodyPreview=\s*(?:<!doctype\s+html\b|<html\b)/i.test(raw);
            const missingScript = status === 404 || status === 410;
            if (htmlAt200 || missingScript) {
              const pattern = htmlAt200 ? 'script_html_2xx' : 'script_http_missing';
              const shapeKey = [sourceLogIndex, runtimeExecutionKey(activeProviderRoute), pattern].join('\u0000');
              if (!sourceScriptShapeSeen.has(shapeKey)) {
                sourceScriptShapeSeen.add(shapeKey);
                sourceScriptShapeDiagnostics.push({
                  ...activeProviderRoute,
                  phase: 'provider-runtime-pre-player',
                  expectedResource: 'javascript_episode_source',
                  pattern,
                  httpStatusClass: htmlAt200 ? '2xx' : '4xx',
                  proofAuthority: false, publicationAuthority: false,
                  nativePlaybackAuthority: false, providerJsMutationAllowed: false,
                  coreOrManifestProposalAllowed: false,
                });
              }
            }
          }
          const kind = /\.m3u8$/i.test(pathname)
            ? 'hls'
            : /(?:\/embed(?:[-/]|$)|\/e\/[^/]+)/i.test(pathname)
              ? 'player-page'
              : '';
          const host = kind === 'player-page' ? rawHost : '';
          const hostSafe = kind === 'hls'
            || /^(?=.{1,253}$)[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$/.test(host);
          const routeKey = runtimeExecutionKey(activeProviderRoute);
          if (
            kind && hostSafe
            && prePlayerFetchHostOutcomes.filter((row) =>
              runtimeExecutionKey(row) === routeKey).length < 12
          ) {
            prePlayerFetchHostOutcomes.push({
              ...activeProviderRoute,
              source: 'plugin-runtime-fetch-sequence',
              phase: 'provider-runtime-pre-player',
              kind,
              sequence: Math.min(999, prePlayerFetchSequence),
              host,
              httpStatus: status,
              proofAuthority: false, publicationAuthority: false,
              nativePlaybackAuthority: false, providerJsMutationAllowed: false,
            });
          }
        }
        if (/\.m3u8(?:[?#]|$)/i.test(url) && Number.isInteger(status)) {
          if (status >= 200 && status < 300) hlsPlaylist2xxDuringRoute = true;
          const route = runtimeExecutionKey(activeProviderRoute);
          const key = route + '\u0000' + url;
          const previous = mediaRootStatuses.get(key) || [];
          if (
            status === 403
            && previous.some((value) => value >= 200 && value < 300)
            && !prePlayerMediaRootTransitions.some((row) =>
              runtimeExecutionKey(row) === route
              && row.pattern === 'same_media_root_2xx_then_403')
          ) {
            prePlayerMediaRootTransitions.push({
              ...activeProviderRoute,
              source: 'plugin-runtime-fetch-sequence',
              kind: 'hls',
              pattern: 'same_media_root_2xx_then_403',
              phase: 'provider-runtime-pre-player',
              proofAuthority: false, publicationAuthority: false,
              nativePlaybackAuthority: false, providerJsMutationAllowed: false,
            });
          }
          previous.push(status);
          mediaRootStatuses.set(key, previous.slice(-4));
        }
      }
    }
    const repositoryBeginAt = raw.indexOf('FIELD_NATIVE_REPOSITORY_LOAD_BEGIN ');
    if (repositoryBeginAt >= 0) {
      const f = fields(raw.slice(repositoryBeginAt).trim());
      const key = repositoryKey(sourceLogIndex, f);
      const context = repositoryLoadContexts.get(key) || {};
      context.manifestHost = safeRepositoryHost(f.manifest_host);
      repositoryLoadContexts.set(key, context);
    }
    const repositoryErrorAt = raw.indexOf('FIELD_NATIVE_REPOSITORY_LOAD_ERROR ');
    if (repositoryErrorAt >= 0) {
      const f = fields(raw.slice(repositoryErrorAt).trim());
      const key = repositoryKey(sourceLogIndex, f);
      const context = repositoryLoadContexts.get(key) || {};
      context.unrecognizedFormat = f.reason === 'install_failed'
        && /^Failed to parse repository: unrecognized format$/i.test(decode(f.error64).trim());
      repositoryLoadContexts.set(key, context);
    }
    // A separate addon-logo DNS exception is corroboration, not proof that
    // the manifest was malformed. Require identical client/fixture/host.
    const logoAt = raw.indexOf('FIELD_NATIVE_ADDON_LOGO ');
    if (logoAt >= 0) {
      const f = fields(raw.slice(logoAt).trim());
      if (f.state === 'error' && Number(f.status) === 0
          && decode(f.content_type64) === 'UnknownHostException') {
        const key = repositoryKey(sourceLogIndex, f);
        const context = repositoryLoadContexts.get(key) || {};
        context.logoDnsHost = safeRepositoryHost(decode(f.host64));
        repositoryLoadContexts.set(key, context);
      }
    }
    const httpAt = raw.indexOf('FIELD_NATIVE_REPOSITORY_HTTP_RESPONSE ');
    if (httpAt >= 0) {
      const f = fields(raw.slice(httpAt).trim());
      const status = Number(f.status);
      let httpHost = '';
      try { httpHost = safeRepositoryHost(new URL(f.endpoint).hostname); } catch (_) {}
      if (f.kind === 'manifest' && httpHost
          && Number.isInteger(status) && status >= 200 && status <= 599
          && ['tv', 'mobile', 'desktop'].includes(f.client)) {
        const key = repositoryHttpKey(sourceLogIndex, f.client, httpHost);
        repositoryHttpByHost.set(key, status);
      }
    }
    const loadAt = raw.indexOf('FIELD_NATIVE_PROVIDER_LOAD_ERROR ');
    if (loadAt >= 0) {
      const f = fields(raw.slice(loadAt).trim());
      const reason = safeText(f.reason || decode(f.error64) || 'unknown', 240);
      const failureClass = providerLoadFailureClass(reason);
      providerLoadObservations.push({
        client: f.client || 'unknown',
        fixture: f.fixture || 'unknown',
        provider: decode(f.provider64).toLowerCase(),
        reason,
        failureClass,
        __repositoryKey: repositoryKey(sourceLogIndex, f),
      });
    }

    // This is the official PluginManager.enabledScrapers + supportsType gate,
    // not a provider extraction failure. Whitelist every field; never persist
    // arbitrary log content, credentials, URLs, or invented success authority.
    const selectionAt = raw.indexOf('FIELD_NATIVE_PROVIDER_APP_SELECTION ');
    if (selectionAt >= 0) {
      const f = fields(raw.slice(selectionAt).trim());
      const provider = decode(f.provider64).trim().toLowerCase();
      const requestType = String(f.request_type || '').trim().toLowerCase();
      const fixture = String(f.fixture || '').trim();
      const eligible = f.eligible === 'true';
      const reason = eligible ? 'selected' : String(f.reason || '');
      if (
        f.client === 'tv'
        && /^[a-z0-9][a-z0-9_-]{0,95}$/.test(provider)
        && /^[a-z0-9][a-z0-9-]{0,95}$/.test(fixture)
        && ['movie', 'tv', 'anime'].includes(requestType)
        && (eligible || APP_SELECTION_REASONS.has(reason))
      ) {
        appSelectionObservations.push({
          client: 'tv', fixture, provider, requestType,
          eligible,
          reason,
          pluginsEnabled: f.plugins_enabled === 'true' ? true
            : f.plugins_enabled === 'false' ? false : null,
          runtimeEnabled: f.runtime_enabled === 'true' ? true
            : f.runtime_enabled === 'false' ? false : null,
          manifestEnabled: f.manifest_enabled === 'true' ? true
            : f.manifest_enabled === 'false' ? false : null,
          supportedType: f.supported_type === 'true' ? true
            : f.supported_type === 'false' ? false : null,
          proofAuthority: false, publicationAuthority: false,
          providerJsMutationAllowed: false,
        });
      }
    }

    const quickAt = raw.indexOf('FIELD_NATIVE_QUICKJS_DIAGNOSTIC ');
    if (quickAt >= 0) {
      const f = fields(raw.slice(quickAt).trim());
      const provider = decode(f.provider64).trim().toLowerCase();
      const phase = String(f.phase || '');
      const category = String(f.category || '');
      const requestTypeRaw = String(f.request_type || '');
      const fixture = String(f.fixture || '');
      const quickKey = [f.client, fixture, provider].join('\\0');
      let requestType = requestTypeRaw;
      let requestTypeProvenance = 'explicit_marker';
      if (phase === 'call') {
        if (['movie', 'tv', 'anime'].includes(requestTypeRaw)) {
          pendingQuickJsCalls.set(quickKey, requestTypeRaw);
        } else {
          pendingQuickJsCalls.delete(quickKey);
        }
      } else if (['result', 'error', 'missing_export'].includes(phase)) {
        const observedCallType = pendingQuickJsCalls.get(quickKey);
        pendingQuickJsCalls.delete(quickKey);
        if (requestTypeRaw === 'unknown' &&
            ['movie', 'tv', 'anime'].includes(observedCallType)) {
          requestType = observedCallType;
          requestTypeProvenance = 'prior_observed_call';
        }
      }
      if (
        ['tv', 'mobile', 'desktop'].includes(f.client)
        && /^[a-z0-9][a-z0-9_-]{0,95}$/.test(provider)
        && /^[a-z0-9][a-z0-9-]{0,95}$/.test(fixture)
        && QUICKJS_PHASES.has(phase)
        && QUICKJS_ERROR_CATEGORIES.has(category)
        && ['unknown', 'movie', 'tv', 'anime'].includes(requestType)
        && /^\d{1,3}$/.test(String(f.count || ''))
      ) {
        quickJsDiagnostics.push({
          client: f.client, provider, fixture, phase, category,
          requestType, requestTypeProvenance,
          count: Math.min(100, Number(f.count)),
          proofAuthority: false, publicationAuthority: false,
          nativePlaybackAuthority: false, providerJsMutationAllowed: false,
        });
      }
    }

    const runtimeLogAt = raw.indexOf('FIELD_NATIVE_RUNTIME_LOG_DIAGNOSTIC ');
    if (runtimeLogAt >= 0) {
      const row = fields(raw.slice(runtimeLogAt).trim());
      const provider = decode(row.provider64).trim().toLowerCase();
      const fixture = String(row.fixture || '');
      if (row.client === 'tv'
        && /^[a-z0-9][a-z0-9_-]{0,95}$/.test(provider)
        && /^[a-z0-9][a-z0-9-]{0,95}$/.test(fixture)
        && RUNTIME_LOG_PHASES.has(row.phase)
        && RUNTIME_LOG_CATEGORIES.has(row.category)
        && ['unknown', '1xx', '2xx', '3xx', '4xx', '5xx'].includes(row.http_class)
        && RUNTIME_RESOURCE_HINTS.has(row.resource_kind || 'unknown')
        && RUNTIME_SHAPE_HINTS.has(row.response_shape || 'unknown')
        && row.owner === 'client_runtime_unattributed'
        && row.provider_mutation_allowed === 'false'
        && row.proof_authority === 'false'
        && row.raw_content_logged === 'false'
        && runtimeLogDiagnostics.length < 400) {
        runtimeLogDiagnostics.push({
          client:'tv', provider, fixture,
          phase:row.phase, category:row.category, httpClass:row.http_class,
          resourceKindHint:row.resource_kind || 'unknown',
          responseShapeHint:row.response_shape || 'unknown',
          failureDomain:'client_runtime_unattributed',
          providerMutationEligible:false, nativePlaybackAuthority:false,
          proofAuthority:false, publicationAuthority:false,
        });
      }
    }

    const promiseAt = raw.indexOf('FIELD_NATIVE_TV_PROMISE_CONTROL ');
    if (promiseAt >= 0) {
      const f = fields(raw.slice(promiseAt).trim());
      const sync = Number(f.sync_count);
      const awaited = Number(f.async_count);
      const fixture = String(f.fixture || '');
      if (f.client === 'tv' && f.test_only === 'true'
          && f.provider_media === 'false' && f.proof_authority === 'false'
          && /^[a-z0-9][a-z0-9-]{0,95}$/.test(fixture)
          && /^-?[0-9]{1,2}$/.test(String(f.sync_count || ''))
          && /^-?[0-9]{1,2}$/.test(String(f.async_count || ''))
          && sync >= -1 && sync <= 8 && awaited >= -1 && awaited <= 8) {
        const status = sync !== 1 ? 'baseline_failed'
          : awaited !== 1 ? 'promise_delivery_gap' : 'bridge_ok';
        if (PROMISE_CONTROL_STATUSES.has(status)) {
          quickJsPromiseControls.push({
            client: 'tv', fixture, status,
            proofAuthority: false, publicationAuthority: false,
            nativePlaybackAuthority: false, providerJsMutationAllowed: false,
          });
        }
      }
    }

    const executionErrorAt = raw.indexOf('FIELD_NATIVE_ERROR ');
    if (executionErrorAt >= 0) {
      const f = fields(raw.slice(executionErrorAt).trim());
      const provider = decode(f.provider64).trim().toLowerCase();
      const errorText = decode(f.error64).trim();
      const fixture = String(f.fixture || '');
      const requestType = String(f.request_type || '').toLowerCase();
      const duration = Number(f.duration_ms);
      const hardTimeout = /^provider_hard_timeout_ms=([0-9]{1,6})$/.exec(errorText);
      if (f.client === 'tv'
          && /^[a-z0-9][a-z0-9_-]{0,95}$/.test(provider)
          && /^[a-z0-9][a-z0-9-]{0,95}$/.test(fixture)
          && ['movie', 'tv', 'anime'].includes(requestType)
          && f.route_mode === 'declared'
          && hardTimeout && Number(hardTimeout[1]) >= 1000
          && Number(hardTimeout[1]) <= 180000
          && Number.isFinite(duration) && duration >= 1000
          && duration <= 180000) {
        nativeExecutionDiagnostics.push({
          client: 'tv', provider, fixture, requestType,
          failureClass: 'provider_hard_timeout',
          observedDurationMs: Math.floor(duration),
          configuredTimeoutMs: Number(hardTimeout[1]),
          proofAuthority: false, publicationAuthority: false,
          nativePlaybackAuthority: false, providerJsMutationAllowed: false,
        });
      }
      // Any provider execution error terminates pre-player sequence authority.
      activeProviderRoute = null;
    }

    const resultAt = raw.indexOf('FIELD_NATIVE_RESULT ');
    if (resultAt >= 0) {
      const f = fields(raw.slice(resultAt).trim());
      if(f.enabled!=='false')recordOfficialNativeRouteType(sourceLogIndex,f);
      const returnedCount = Math.max(0, Number(f.count ?? f.returned ?? 0) || 0);
      const elapsedMs = Number(f.duration_ms);
      // This signal is intentionally only a temporal correlation. A 2xx HLS
      // reply plus a completed 0-stream result near a common 25s JS budget
      // calls for Core/ProviderBase/runtime discrimination, not a provider
      // mutation or a decoded-playback claim.
      if (
        activeProviderRoute && hlsPlaylist2xxDuringRoute
        && f.client === 'tv' && f.route_mode === 'declared'
        && f.enabled === 'true' && returnedCount === 0
        && Number.isFinite(elapsedMs) && elapsedMs >= 24000 && elapsedMs <= 32000
        && decode(f.provider64).trim().toLowerCase() === activeProviderRoute.provider
        && String(f.fixture || '').trim().toLowerCase() === activeProviderRoute.fixture
        && String(f.request_type || '').trim().toLowerCase() === activeProviderRoute.requestType
      ) {
        prePlayerMediaRootTransitions.push({
          ...activeProviderRoute,
          source: 'plugin-runtime-fetch-sequence',
          kind: 'hls',
          pattern: 'hls_playlist_2xx_near_25s_zero_preplayer',
          phase: 'provider-runtime-pre-player',
          proofAuthority: false, publicationAuthority: false,
          nativePlaybackAuthority: false, providerJsMutationAllowed: false,
        });
      }
      resultRows.push({
        client: f.client || 'unknown',
        fixture: f.fixture || 'unknown',
        provider: decode(f.provider64),
        requestType: String(f.request_type || 'unknown').toLowerCase(),
        routeMode: String(f.route_mode || 'declared').toLowerCase(),
        enabled: f.enabled === 'true',
        count: returnedCount,
      });
      activeProviderRoute = null;
    }

    // Network probe is independent of the official player. Never claim that
    // its status is a decoded playback failure, but preserve terminal HTTP
    // errors as a source/run-bounded diagnosis (no media URL, host or headers).
    const transportAt = raw.indexOf('FIELD_NATIVE_TRANSPORT ');
    if (transportAt >= 0) {
      const t = fields(raw.slice(transportAt).trim());
      const provider = decode(t.provider64).trim().toLowerCase();
      const fixture = String(t.fixture || '').trim().toLowerCase();
      const requestType = String(t.request_type || '').trim().toLowerCase();
      const status = Number(t.status);
      const index = Number(t.index);
      const state = String(t.state || '');
      const kind = String(t.kind || '');
      if (
        ['tv', 'mobile', 'desktop'].includes(String(t.client || '').toLowerCase())
        && provider && fixture && ['movie', 'tv', 'anime'].includes(requestType)
        && Number.isInteger(index) && index >= 0 && index <= 40
      ) {
        transportTopologyByMedia.set(mediaProbeKey({
          sourceLogIndex, client: t.client, fixture, provider, requestType, index,
        }), {
          transportAudioTrackCount: Number.isFinite(Number(t.audio_track_count)) ? Number(t.audio_track_count) : -1,
          transportAudioTrackLanguages: decode(t.audio_track_languages64),
          transportSubtitleTrackCount: Number.isFinite(Number(t.subtitle_track_count)) ? Number(t.subtitle_track_count) : -1,
          transportSubtitleTrackLanguages: decode(t.subtitle_track_languages64),
        });
        if (t.client === 'tv' && t.route_mode === 'declared') {
          const key = mediaProbeKey({
            sourceLogIndex, client: t.client, fixture, provider, requestType, index,
          });
          const validHls = kind === 'hls' && state === 'ok'
            && Number.isInteger(status) && status >= 200 && status < 300
            && t.extm3u === 'true'
            && t.hls_child_kind === 'media'
            && t.hls_chain_reason === 'media_playlist_child';
          const receipt = validHls ? 'hls_media_child' : 'not_observed';
          const existing = nativeMediaReceiptByRoute.get(key);
          nativeMediaReceiptByRoute.set(key,
            existing === undefined || existing === receipt ? receipt : 'conflicting');
        }
      }
      // The independent HLS GET may see HTTP 200 but a malformed
      // master -> master chain. Retain this exact route-scoped *shape*
      // without inferring provider ownership or a decoded terminal media.
      const malformedHlsChild = (
        kind === 'hls' && state === 'dead'
        && status >= 200 && status <= 299
        && t.hls_root_kind === 'multivariant'
        && t.hls_child_kind === 'multivariant'
        && t.hls_chain_reason === 'child_unexpected_multivariant'
      );
      // An independent terminal HLS/DASH GET can contradict a nominal READY
      // without proving who owns the failure. Scope strictly to source file,
      // provider, fixture, canonical media type and stream index; persist no URL.
      if (['tv','mobile','desktop'].includes(String(t.client || '').toLowerCase())
          && /^[a-z0-9][a-z0-9_-]{0,95}$/.test(provider)
          && /^[a-z0-9][a-z0-9-]{0,95}$/.test(fixture)
          && ['movie','tv','anime'].includes(requestType)
          && ['hls','dash','video'].includes(kind)
          && ['dead','error'].includes(state)
          && Number.isInteger(index) && index >= 0 && index <= 40
          && Number.isInteger(status) && status >= 400 && status <= 599) {
        independentTransportConflictByMedia.set(mediaProbeKey({
          sourceLogIndex, client: t.client, provider, fixture, requestType, index,
        }), status);
      }
      if (t.client === 'tv' && t.route_mode === 'declared'
          && /^[a-z0-9][a-z0-9_-]{0,95}$/.test(provider)
          && /^[a-z0-9][a-z0-9-]{0,95}$/.test(fixture)
          && ['movie', 'tv', 'anime'].includes(requestType)
          && TERMINAL_TRANSPORT_STATES.has(state)
          && TERMINAL_TRANSPORT_KINDS.has(kind)
          && Number.isInteger(index) && index >= 0 && index <= 40
          && Number.isInteger(status)
          && ((status >= 400 && status <= 599) || malformedHlsChild)) {
        terminalTransportDiagnostics.push({
          client: 'tv', fixture, provider, requestType, index,
          source: 'independent-terminal-transport-probe',
          state, kind, httpStatus: status,
          ...(malformedHlsChild ? {
            hlsRootKind: 'multivariant',
            hlsChildKind: 'multivariant',
            hlsChainReason: 'child_unexpected_multivariant',
            failureClass: 'hls_independent_child_manifest_type_mismatch',
          } : {}),
          proofAuthority: false, publicationAuthority: false,
          nativePlaybackAuthority: false, providerJsMutationAllowed: false,
        });
      }
    }

    const rowAt = raw.indexOf('FIELD_NATIVE_ROW ');
  if (rowAt >= 0) {
    const f = fields(raw.slice(rowAt).trim());
    recordOfficialNativeRouteType(sourceLogIndex,f);
    const type = decode(f.type64);
    const title = decode(f.title64);
    if (type === RUNTIME_ERROR_SENTINEL || title === RUNTIME_ERROR_SENTINEL) {
      const observation = {
        client: f.client || 'unknown',
        fixture: f.fixture || 'unknown',
        provider: decode(f.provider64),
        requestType: String(f.request_type || 'unknown').toLowerCase(),
        routeMode: String(f.route_mode || 'declared').toLowerCase(),
        index: Number(f.index || 0),
        state: 'runtime_error',
        failureClass: 'client_runtime_error',
        failureDomain: 'client_runtime',
        providerMutationEligible: false,
        failureStage: 'provider_runtime',
        httpStatus: 0,
        errorCode: 'RUNTIME_ERROR_SENTINEL',
        host: '',
        durationSeconds: null,
        loadBytes: 0,
        loadDurationMs: 0,
        observationLayer: 'runtime',
      };
      runtimeSentinelByKey.set(runtimeExecutionKey(observation), observation);
    }
  }

    const marker = raw.indexOf('FIELD_NATIVE_PLAYER ');
    if (marker < 0) continue;
    const f = fields(raw.slice(marker).trim());
    recordOfficialNativeRouteType(sourceLogIndex,f);
    const row = {
      sourceLogIndex,
      client: f.client || 'unknown', fixture: f.fixture || 'unknown', provider: decode(f.provider64),
      requestType: String(f.request_type || 'unknown').toLowerCase(),
      routeMode: String(f.route_mode || 'declared').toLowerCase(),
      index: Number(f.index || 0), state: f.state || 'unknown', engine: f.engine || 'unknown',
      httpStatus: Number(f.http_status || 0), failureStage: f.failure_stage || 'unknown',
      durationSeconds: Number(f.duration_seconds || 0) || null, host: decode(f.host64),
      errorClass: safeText(decode(f.error_class64), 180), errorCode: safeText(decode(f.error_code64), 120),
      exceptionChain: safeText(decode(f.exception_chain64), 800), responseHeaderNames: safeText(decode(f.response_header_names64), 360),
      loadBytes: Math.max(0, Number(f.load_bytes || 0) || 0),
      loadDurationMs: Math.max(0, Number(f.load_duration_ms || 0) || 0),
      mediaDataType: Number.isFinite(Number(f.media_data_type)) ? Number(f.media_data_type) : -1,
      trackType: Number.isFinite(Number(f.track_type)) ? Number(f.track_type) : -1,
      videoWidth: Number.isInteger(Number(f.video_width)) && Number(f.video_width) > 0
        ? Math.min(16384, Number(f.video_width)) : 0,
      videoHeight: Number.isInteger(Number(f.video_height)) && Number(f.video_height) > 0
        ? Math.min(16384, Number(f.video_height)) : 0,
      audioTrackCount: Number.isInteger(Number(f.audio_track_count))
        ? Math.min(64, Math.max(-1, Number(f.audio_track_count))) : -1,
      audioTrackLanguages: decode(f.audio_track_languages64),
      subtitleTrackCount: Number.isInteger(Number(f.subtitle_track_count))
        ? Math.min(64, Math.max(-1, Number(f.subtitle_track_count))) : -1,
      subtitleTrackLanguages: decode(f.subtitle_track_languages64),
      media3TrackState: MEDIA3_TRACK_STATES.has(f.media3_track_state)
        ? f.media3_track_state : 'not_observed',
      media3AudioFormats: media3BoundedCount(f.media3_audio_formats),
      media3AudioSupported: media3BoundedCount(f.media3_audio_supported),
      media3AudioSelected: media3BoundedCount(f.media3_audio_selected),
      media3AudioLanguages: media3Languages(f.media3_audio_languages64),
      media3TextFormats: media3BoundedCount(f.media3_text_formats),
      media3TextSupported: media3BoundedCount(f.media3_text_supported),
      media3TextSelected: media3BoundedCount(f.media3_text_selected),
      media3TextLanguages: media3Languages(f.media3_text_languages64),
    };
    readerRows.push(row);
  }
}

for (const row of readerRows) {
  Object.assign(row, transportTopologyByMedia.get(mediaProbeKey(row)) || {});
  // The independent probe may use a different Referer/cookie context; this
  // is a diagnostic conflict, NOT a direct official player failure.
  const independentStatus = independentTransportConflictByMedia.get(mediaProbeKey(row));
  if (Number.isInteger(independentStatus)) {
    row.independentTransportConflict = true;
    row.independentTransportStatus = independentStatus;
  }
  row.failureClass = readerFailureClass(row);
  row.failureDomain = readerFailureDomain(row);
  row.providerMutationEligible = providerMutationEligible(row);
  row.signature = readerSignature({ ...row, requestType: row.requestType });
}

const runtimeSentinelObservations = [...runtimeSentinelByKey.values()];
const brainReaderRows = readerRows.filter((row) => !runtimeSentinelByKey.has(runtimeExecutionKey(row)));
const runtimeSentinelReaderRows = readerRows.filter((row) => runtimeSentinelByKey.has(runtimeExecutionKey(row)));
const brainResultRows = resultRows.filter((row) => !runtimeSentinelByKey.has(runtimeExecutionKey(row)));
// A read-only native Media3 witness can distinguish a missing Compose track
// menu from absent player track selections. Neither is audible-output proof.
// No provider mutation, work identity or certification is inferred.
const nativeTvMedia3TrackDiagnostics = brainReaderRows.filter(row=>
  row.client==='tv' && row.media3TrackState!=='not_observed'
  && row.routeMode!=='capability_probe'
).slice(0,256).map(row=>{
  const observed=row.media3TrackState==='observed' && row.state==='ready'
    && row.videoWidth>0 && row.videoHeight>0;
  // Media3 track-format lists are not necessarily selectable alternatives.
  // Never label a single default audio format a broken track-selection UI,
  // and refuse impossible counts supplied by untrusted native logs.
  const coherent=(formats,supported,selected)=>
    formats>=0 && supported>=0 && selected>=0
    && supported<=formats && selected<=supported;
  const audioCoherent=coherent(row.media3AudioFormats,
    row.media3AudioSupported,row.media3AudioSelected);
  const textCoherent=coherent(row.media3TextFormats,
    row.media3TextSupported,row.media3TextSelected);
  const audioUiGap=observed && audioCoherent && row.media3AudioSupported>=2
    && row.media3AudioSelected>0 && row.audioTrackCount===0;
  const subtitleUiGap=observed && textCoherent && row.media3TextSupported>0
    && row.subtitleTrackCount===0;
  return {
    client:'tv', provider:String(row.provider||'').toLowerCase(),
    fixture:row.fixture, requestType:row.requestType, index:row.index,
    // Required to join exactly ONE source-log/native route. A different
    // provider/fixture replay cannot lend track data to this reader.
    sourceLogIndex:row.sourceLogIndex,
    media3TrackState:row.media3TrackState,
    media3AudioFormats:row.media3AudioFormats,
    media3AudioSupported:row.media3AudioSupported,
    media3AudioSelected:row.media3AudioSelected,
    media3AudioLanguages:row.media3AudioLanguages,
    media3TextFormats:row.media3TextFormats,
    media3TextSupported:row.media3TextSupported,
    media3TextSelected:row.media3TextSelected,
    media3TextLanguages:row.media3TextLanguages,
    uiAudioTrackCount:row.audioTrackCount,
    uiSubtitleTrackCount:row.subtitleTrackCount,
    audioUiObserverGap:audioUiGap,
    subtitleUiObserverGap:subtitleUiGap,
    diagnosis:audioUiGap||subtitleUiGap
      ? 'native_tracks_present_but_tv_ui_unverified'
      : 'native_tracks_observation_inconclusive',
    nextEvidenceTool:audioUiGap||subtitleUiGap
      ? 'official_player_track_menu_vs_media3'
      : 'official_player_track_snapshot',
    proofAuthority:false, publicationAuthority:false,
    nativePlaybackAuthority:false, providerJsMutationAllowed:false,
    contentIdentityAuthority:false, rawAddressRetained:false,
  };
});


const declaredRows = brainReaderRows.filter((row) => row.routeMode !== 'capability_probe');
const capabilityRows = brainReaderRows.filter((row) => row.routeMode === 'capability_probe');
const failures = declaredRows.filter(isReaderFailure);
const providerEligibleFailures = failures.filter((row) => row.providerMutationEligible);
const harnessObservationFailures = failures.filter((row) => row.failureDomain === 'harness_observation');
// An incomplete media-format, subtitle or duration witness is *unresolved
// evidence*, not proof that the official NuvioTV client crashed. Keep the
// total native reader failure count intact and publication fail-closed.
const unresolvedMediaFailures = failures.filter((row) => row.failureDomain === 'unresolved_media');
const clientRuntimeFailures = [
  ...failures.filter((row) => row.failureDomain === 'client_runtime'),
  ...runtimeSentinelObservations,
];
const declaredHealthy = declaredRows.filter((row) => !isReaderFailure(row));
const capabilityFailures = capabilityRows.filter(isReaderFailure);
const capabilityHealthy = capabilityRows.filter((row) => !isReaderFailure(row));

const declaredResultRows = brainResultRows.filter((row) => row.routeMode !== 'capability_probe');
const capabilityResultRows = brainResultRows.filter((row) => row.routeMode === 'capability_probe');
const enabledDeclaredResults = declaredResultRows.filter((row) => row.enabled);
const extractionFailures = enabledDeclaredResults.filter((row) => row.count === 0);
const extractionHealthy = enabledDeclaredResults.filter((row) => row.count > 0);
const ignoredDisabledExtractionFailures = declaredResultRows.filter((row) => !row.enabled && row.count === 0);
const systemicExtraction = classifySystemicExtraction(enabledDeclaredResults);
const systemicExtractionKeys = systemicExtraction.systemicExecutionKeys;
const systemicExtractionFailures = extractionFailures.filter((row) => systemicExtractionKeys.has(extractionExecutionKey(row)));
const providerExtractionFailures = extractionFailures.filter((row) => !systemicExtractionKeys.has(extractionExecutionKey(row)));

// A native getStreams() returning zero alongside an *unattributed* global
// PluginRuntime fetch failure is evidence of transport ambiguity, not proof
// that provider JS needs mutation. Require the exact app-selected route and a
// separate observed QuickJS zero. Global logs cannot establish ownership.
function nativeZeroRouteKey(row) {
  return [row.client, row.fixture, String(row.provider || '').toLowerCase(), row.requestType].join('\0');
}
const selectedNativeRoutesForTransport = new Set(appSelectionObservations
  .filter((row) => row.eligible === true)
  .map(nativeZeroRouteKey));
const nativeQuickJsZeroRoutes = new Set(quickJsDiagnostics
  .filter((row) => row.phase === 'result' && row.count === 0)
  .map(nativeZeroRouteKey)
  .filter((key) => selectedNativeRoutesForTransport.has(key)));
const nativeTransportAmbiguityKeys = new Set();
for (const observed of runtimeLogDiagnostics) {
  if (observed.client !== 'tv' || ![
    'fetch_error', 'async_fetch_error', 'response_decode_error',
  ].includes(observed.phase)) continue;
  const observedPrefix = [observed.client, observed.fixture, observed.provider].join('\0') + '\0';
  for (const key of nativeQuickJsZeroRoutes) {
    if (key.startsWith(observedPrefix)) nativeTransportAmbiguityKeys.add(key);
  }
}
// A positive Node minimal *and* enriched output on the exact native
// provider/fixture, followed by a selected QuickJS zero, is a demonstrated
// cross-runtime disagreement. A single-log source scope and one matching
// native route are required: Node provenance never grants media or provider
// mutation authority, and multi-log aggregates cannot borrow a witness.
const nativeNodePositiveNativeZeroKeys = new Set();
if (logPaths.length === 1) {
  for (const row of nodeContextRelationByScope.values()) {
    if (row.client !== 'tv' || row.relation !== 'overlap_observed'
        || !Number.isInteger(row.exactUrlOverlap) || row.exactUrlOverlap <= 0
        || !Number.isInteger(row.enrichedCount) || row.enrichedCount <= 0
        || !Number.isInteger(row.minimalCount) || row.minimalCount <= 0
        || row.proofAuthority !== false
        || row.publicationAuthority !== false
        || row.providerJsMutationAllowed !== false) continue;
    const prefix = [row.client, row.fixture, row.provider].join('\0') + '\0';
    const routes = [...nativeQuickJsZeroRoutes].filter(key => key.startsWith(prefix));
    if (routes.length !== 1) continue;
    nativeNodePositiveNativeZeroKeys.add(routes[0]);
    // No HTTP error attribution is claimed. This is diagnostic deferral of
    // a provider-local JS mutation pending the official runtime differential.
    nativeTransportAmbiguityKeys.add(routes[0]);
  }
}
const nativeTransportAmbiguityFailures = providerExtractionFailures.filter(
  (row) => nativeTransportAmbiguityKeys.has(nativeZeroRouteKey(row))
);

const readerPlans = evidence.complete ? providerEligibleFailures.map((row) => {
  const failureEvidence = {
    invoked: true,
    signature: row.signature,
    request: { mediaType: row.requestType },
    stages: {
      reader: {
        attempted: true,
        observed: true,
        state: row.state,
        failureClass: row.failureClass,
        failureStage: row.failureStage,
        httpStatus: row.httpStatus,
        errorCode: row.errorCode,
        errorClass: row.errorClass,
        durationSeconds: row.durationSeconds,
        loadBytes: row.loadBytes,
        loadDurationMs: row.loadDurationMs,
        mediaDataType: row.mediaDataType,
        trackType: row.trackType,
      },
    },
  };
  const plan = planRepair(failureEvidence, { signature: row.signature, maxHypotheses: 3 });
  return {
    provider: String(row.provider || '').toLowerCase(), client: row.client, fixture: row.fixture,
    requestType: row.requestType, routeMode: row.routeMode, index: row.index,
    state: row.state, failureClass: row.failureClass, failureDomain: row.failureDomain,
    providerMutationEligible: true, failureStage: row.failureStage,
    httpStatus: row.httpStatus, errorCode: row.errorCode, errorClass: row.errorClass,
    host: row.host, durationSeconds: row.durationSeconds,
    loadBytes: row.loadBytes, loadDurationMs: row.loadDurationMs,
    mediaDataType: row.mediaDataType, trackType: row.trackType,
    signature: row.signature, action: plan.action, exitReason: plan.exitReason,
    hypotheses: plan.hypotheses.map((hypothesis) => ({
      id: hypothesis.id,
      capabilities: [...(hypothesis.capabilities || [])],
      actions: [...(hypothesis.actions || [])],
    })),
  };
}) : [];

const extractionPlans = evidence.complete ? providerExtractionFailures.map((row) => {
  const signature = extractionSignature(row);
  if (nativeTransportAmbiguityKeys.has(nativeZeroRouteKey(row))) {
    // Preserve the actual zero (the canonical ingester relies on
    // media_extraction_gap), but do not call the provider repair generator.
    // The global client-runtime error may belong to a different request.
    return {
      provider: String(row.provider || '').toLowerCase(), client: row.client, fixture: row.fixture,
      requestType: row.requestType, routeMode: row.routeMode, index: -1,
      state: 'empty', failureClass: 'media_extraction_gap',
      failureDomain: 'client_provider_execution_unresolved',
      providerMutationEligible: false, coreOrManifestProposalAllowed: false,
      nativeTransportUnattributed: true, diagnosticOnly: true,
      nativePlaybackAuthority: false, proofAuthority: false, publicationAuthority: false,
      failureStage: nativeNodePositiveNativeZeroKeys.has(nativeZeroRouteKey(row))
        ? 'node_native_provider_execution_differential'
        : 'native_provider_fetch_transport_unresolved',
      httpStatus: 0, errorCode: '', errorClass: '', host: '', durationSeconds: null,
      loadBytes: 0, loadDurationMs: 0, mediaDataType: -1, trackType: -1, returnedCount: 0,
      signature, action: 'compare_native_okhttp_with_same_work_node_before_repair',
      exitReason: nativeNodePositiveNativeZeroKeys.has(nativeZeroRouteKey(row))
        ? 'node_minimal_positive_native_quickjs_zero_same_fixture'
        : 'unattributed_runtime_fetch_failure_with_native_zero',
      sourceScriptShapePatterns: [], sourceScriptShapeNextAction: null,
      hypotheses: [{
        id: 'native-client-transport-differential',
        capabilities: ['runtime', 'network', 'transport'],
        actions: [
          'compare source-pinned Node and official client on the same work',
          'classify native HTTP/TLS/DNS transport without provider attribution',
          'repair Core or runtime only after real causal ownership is established',
        ],
      }],
    };
  }
  const sourceScriptShapes = sourceScriptShapeDiagnostics.filter((item) =>
    item.client === row.client && item.provider === String(row.provider || '').toLowerCase()
    && item.fixture === row.fixture && item.requestType === row.requestType
  ).map((item) => item.pattern).slice(0, 12);
  const failureEvidence = {
    invoked: true,
    signature,
    request: { mediaType: row.requestType },
    stages: { media: { attempted: true, found: false } },
  };
  const plan = planRepair(failureEvidence, { signature, maxHypotheses: 3 });
  return {
    provider: String(row.provider || '').toLowerCase(), client: row.client, fixture: row.fixture,
    requestType: row.requestType, routeMode: row.routeMode, index: -1,
    state: 'empty', failureClass: plan.failureClass, failureDomain: 'provider_extraction',
    providerMutationEligible: true, failureStage: 'media_extraction',
    httpStatus: 0, errorCode: '', errorClass: '', host: '', durationSeconds: null,
    loadBytes: 0, loadDurationMs: 0, mediaDataType: -1, trackType: -1, returnedCount: 0,
    signature, action: plan.action, exitReason: plan.exitReason,
    sourceScriptShapePatterns: [...new Set(sourceScriptShapes)],
    sourceScriptShapeNextAction: sourceScriptShapes.length
      ? 'inspect_current_catalogue_script_response_before_provider_mutation' : null,
    hypotheses: plan.hypotheses.map((hypothesis) => ({
      id: hypothesis.id,
      capabilities: [...(hypothesis.capabilities || [])],
      actions: [...(hypothesis.actions || [])],
    })),
  };
}) : [];
const systemicExtractionPlans = evidence.complete ? systemicExtractionFailures.map((row) => {
  const signature = `${row.requestType}:runtime_contract_drift:${String(row.client || 'unknown').toLowerCase()}:${row.fixture}`;
  const plan = planRepair({
    invoked: true,
    contractDrift: true,
    signature,
    request: { mediaType: row.requestType },
  }, { signature, maxHypotheses: 3 });
  return {
    provider: String(row.provider || '').toLowerCase(), client: row.client, fixture: row.fixture,
    requestType: row.requestType, routeMode: row.routeMode, index: -1,
    state: 'empty', failureClass: 'runtime_contract_drift', failureDomain: 'client_runtime',
    providerMutationEligible: false, coreOrManifestProposalAllowed: true,
    failureStage: 'provider_runtime_compat', returnedCount: 0, signature,
    action: plan.action, exitReason: plan.exitReason,
    hypotheses: plan.hypotheses.map((hypothesis) => ({
      id: hypothesis.id,
      capabilities: [...(hypothesis.capabilities || [])],
      actions: [...(hypothesis.actions || [])],
    })),
  };
}) : [];
const plans = [...readerPlans, ...extractionPlans];

const appSelectionIssues = evidence.complete
  ? appSelectionObservations.filter((row) => !row.eligible).map((row) => ({
      client: row.client,
      provider: row.provider,
      fixture: row.fixture,
      requestType: row.requestType,
      failureClass: {
        plugins_globally_disabled: 'client_plugins_globally_disabled',
        scraper_disabled_locally: 'client_scraper_disabled_locally',
        unsupported_media_type: 'client_scraper_media_type_filtered',
        not_selected_by_app: 'client_plugin_selection_mismatch',
      }[row.reason],
      reason: row.reason,
      layer: row.reason === 'unsupported_media_type' ? 'manifest_contract'
        : 'client_state',
      providerJsMutationAllowed: false,
      coreOrManifestProposalAllowed: false,
      proofAuthority: false,
      publicationAuthority: false,
      actions: [
        'inspect actual installed manifest, app plugin switch and persisted enabled state',
        'compare the media-type eligibility and current canonical projection',
        'respect user-disabled plugins and do not patch provider JS or force enable',
        'repeat exact-source native app selection before extraction/decoder assessment',
      ],
    }))
  : [];
const providerLoadIssues = evidence.complete ? [
  ...providerLoadObservations.map((observation) => {
    const {__repositoryKey, ...row} = observation;
    const correlation = repositoryLoadContexts.get(__repositoryKey) || {};
    const corroboratedDns = row.reason === 'repository_install_failed'
      && correlation.unrecognizedFormat === true
      && correlation.manifestHost
      && correlation.manifestHost === correlation.logoDnsHost
      && !repositoryHttpByHost.has(repositoryHttpKey(
        Number(__repositoryKey.split('|')[0]), row.client, correlation.manifestHost
      ));
    const classified = corroboratedDns
      ? {...row, failureClass: 'provider_repository_transport_dns_correlated'}
      : row;
    return {...classified, ...providerLoadRepair(classified)};
  }),
  ...appSelectionIssues,
] : [];

const playerHealthyByRoute = new Map();
for (const row of declaredHealthy) {
  const key = routeKey(row);
  if (!playerHealthyByRoute.has(key)) playerHealthyByRoute.set(key, new Set());
  playerHealthyByRoute.get(key).add(row.client);
}
const extractionHealthyByRoute = new Map();
for (const row of extractionHealthy) {
  const key = routeKey(row);
  if (!extractionHealthyByRoute.has(key)) extractionHealthyByRoute.set(key, new Set());
  extractionHealthyByRoute.get(key).add(row.client);
}
const consensusGrouped = new Map();
for (const plan of plans) {
  const key = `${plan.provider}\u0000${plan.requestType}\u0000${plan.fixture}\u0000${plan.failureClass}`;
  if (!consensusGrouped.has(key)) consensusGrouped.set(key, { plan, clients: new Set() });
  consensusGrouped.get(key).clients.add(plan.client);
}
const crossClientProviderFailures = [...consensusGrouped.values()].filter(({ plan, clients }) => {
  if (plan.providerMutationEligible !== true) return false;
  const key = routeKey(plan);
  const healthy = plan.failureClass === 'media_extraction_gap'
    ? extractionHealthyByRoute.get(key)
    : playerHealthyByRoute.get(key);
  return clients.size >= 2 && !(healthy?.size > 0);
});
const providerLearningAllowed = evidence.complete && crossClientProviderFailures.length > 0;

const grouped = new Map();
for (const plan of plans) {
  const key = `${plan.provider}\u0000${plan.requestType}\u0000${plan.failureClass}`;
  if (!grouped.has(key)) grouped.set(key, []);
  grouped.get(key).push(plan);
}
const priorities = [...grouped.values()]
  .map((rows) => ({
    provider: rows[0].provider,
    requestType: rows[0].requestType,
    failureClass: rows[0].failureClass,
    occurrences: rows.length,
    clients: [...new Set(rows.map((row) => row.client))].sort(),
    fixtures: [...new Set(rows.map((row) => row.fixture))].sort(),
    firstHypothesis: rows[0].hypotheses[0]?.id || null,
    signatures: [...new Set(rows.map((row) => row.signature))].slice(0, 12),
  }))
  .sort((a, b) => b.occurrences - a.occurrences || a.provider.localeCompare(b.provider));

const loadGrouped = new Map();
for (const issue of providerLoadIssues) {
  const key = `${issue.provider}\u0000${issue.failureClass}`;
  if (!loadGrouped.has(key)) loadGrouped.set(key, []);
  loadGrouped.get(key).push(issue);
}
const providerLoadPriorities = [...loadGrouped.values()]
  .map((rows) => ({
    provider: rows[0].provider,
    failureClass: rows[0].failureClass,
    layer: rows[0].layer,
    occurrences: rows.length,
    clients: [...new Set(rows.map((row) => row.client))].sort(),
    fixtures: [...new Set(rows.map((row) => row.fixture))].sort(),
    providerJsMutationAllowed: false,
    coreOrManifestProposalAllowed: rows.some((row) => row.coreOrManifestProposalAllowed === true),
    actions: rows[0].actions,
  }))
  .sort((a, b) => b.occurrences - a.occurrences || a.provider.localeCompare(b.provider));

// Reconcile strict gate with the actual same-log NuvioTV route. Old markers
// can regain a *category* without any provider title, TMDB/fixture inference
// or media certification. Contradictory categories void even a positive join.
for (const [key,row] of identityJoinByScope) {
  const observed=nativeRouteTypeByScope.get(key);
  const contradictory=observed==='conflicting_native_routes'
    || (observed!==undefined&&row.requestType!=='unknown'&&row.requestType!==observed);
  if(contradictory) {
    identityJoinByScope.set(key,{...row,requestType:'unknown',complete:false,
      blockingStage:'conflicting_evidence'});
  }else if(row.requestType==='unknown'&&observed!==undefined) {
    identityJoinByScope.set(key,{...row,requestType:observed});
  }
}
const nativeIdentityJoinDiagnostics=[...identityJoinByScope.values()];
const nativeBuildEnvironmentBlockDiagnostics=[...nativeBuildBlockByScope.entries()]
  .filter(([key,row])=>row!==null
    && identityJoinByScope.get(key)?.complete===false
    && identityJoinByScope.get(key)?.blockingStage===
       'environment_blocked_gradle_dependency_http_429')
  .map(([,row])=>row)
  .sort((a,b)=>a.provider.localeCompare(b.provider)
    ||a.fixture.localeCompare(b.fixture));
const playerObservations = brainReaderRows.map((row) => ({
  provider: String(row.provider || '').toLowerCase(), client: row.client, fixture: row.fixture,
  // READY is only a reader-stage status, never correct-title/episode proof.
  nativeIdentityJoinComplete:identityJoinByScope.get(identityJoinKey(row.sourceLogIndex,row.client,row.fixture,row.provider))?.complete===true,
  nativeIdentityJoinBlockingStage:identityJoinByScope.get(identityJoinKey(row.sourceLogIndex,row.client,row.fixture,row.provider))?.blockingStage||'not_observed',
  contentIdentityCertifiedFromReaderAlone:false,
  requestType: row.requestType, routeMode: row.routeMode, index: row.index,
  sourceLogIndex: row.sourceLogIndex,
  state: row.state, failureClass: row.failureClass, failureDomain: row.failureDomain,
  providerMutationEligible: row.providerMutationEligible, failureStage: row.failureStage,
  httpStatus: row.httpStatus, errorCode: row.errorCode, host: row.host,
  durationSeconds: row.durationSeconds, loadBytes: row.loadBytes, loadDurationMs: row.loadDurationMs,
  playerVideoFormatObserved: row.videoWidth > 0 && row.videoHeight > 0,
  // This is a route-scoped network/reader readiness signal, NOT a media
  // identity, decoded-moving-frame, audio-UI or publication certification.
  nativeMediaTransportKind: nativeMediaReceiptByRoute.get(mediaProbeKey(row)) === 'hls_media_child'
    ? 'hls_media_child' : 'not_observed',
  independentTransportConflict: row.independentTransportConflict === true,
  independentTransportStatus: Number.isInteger(row.independentTransportStatus) ? row.independentTransportStatus : 0,
  playerAudioTrackCount: row.audioTrackCount,
  playerAudioTrackLanguages: row.audioTrackLanguages,
  playerSubtitleTrackCount: row.subtitleTrackCount,
  playerSubtitleTrackLanguages: row.subtitleTrackLanguages,
  transportAudioTrackCount: row.transportAudioTrackCount ?? -1,
  transportAudioTrackLanguages: row.transportAudioTrackLanguages || '',
  transportSubtitleTrackCount: row.transportSubtitleTrackCount ?? -1,
  transportSubtitleTrackLanguages: row.transportSubtitleTrackLanguages || '',
  observationLayer: 'player',
}));
const extractionObservations = providerExtractionFailures.map((row) => {
  const unresolved = nativeTransportAmbiguityKeys.has(nativeZeroRouteKey(row));
  return {
    provider: String(row.provider || '').toLowerCase(), client: row.client, fixture: row.fixture,
    requestType: row.requestType, routeMode: row.routeMode, index: -1,
    state: 'empty', failureClass: 'media_extraction_gap',
    failureDomain: unresolved ? 'client_provider_execution_unresolved' : 'provider_extraction',
    providerMutationEligible: !unresolved, diagnosticOnly: unresolved,
    nativeTransportUnattributed: unresolved,
    failureStage: unresolved
      ? (nativeNodePositiveNativeZeroKeys.has(nativeZeroRouteKey(row))
          ? 'node_native_provider_execution_differential'
          : 'native_provider_fetch_transport_unresolved')
      : 'media_extraction',
    httpStatus: 0, errorCode: '', host: '', durationSeconds: null, loadBytes: 0, loadDurationMs: 0,
    returnedCount: 0, observationLayer: 'extraction',
  };
});
const systemicExtractionObservations = systemicExtractionFailures.map((row) => ({
  provider: String(row.provider || '').toLowerCase(), client: row.client, fixture: row.fixture,
  requestType: row.requestType, routeMode: row.routeMode, index: -1,
  state: 'empty', failureClass: 'runtime_contract_drift', failureDomain: 'client_runtime',
  providerMutationEligible: false, failureStage: 'provider_runtime_compat',
  httpStatus: 0, errorCode: '', host: '', durationSeconds: null, loadBytes: 0, loadDurationMs: 0,
  returnedCount: 0, observationLayer: 'runtime',
}));
const extractionHealthyObservations = extractionHealthy.map((row) => ({
  provider: String(row.provider || '').toLowerCase(), client: row.client, fixture: row.fixture,
  requestType: row.requestType, routeMode: row.routeMode, returnedCount: row.count,
  observationLayer: 'extraction', state: 'non_empty', failureClass: 'healthy',
}));
// No reader can be reached after a genuine zero-stream execution. Requiring
// evidence.complete here discarded exactly the diagnostic needed to understand
// why there was no media. Keep only matched official app-selection + execution
// observations; this is hypothesis-only learning, never provider mutation or
// successful-reader authority.
const nativeSelectedRoutes = new Set(appSelectionObservations
  .filter((row) => row.eligible === true)
  .map((row) => [row.client, row.fixture, row.provider, row.requestType].join('\\0')));
const nativeZeroRoutes = new Set(resultRows
  .filter((row) => row.enabled === true && row.count === 0 && row.routeMode === 'declared')
  .map((row) => [row.client, row.fixture, String(row.provider).toLowerCase(), row.requestType].join('\\0')));
const quickJsUnverifiedObservations = quickJsDiagnostics.filter((row) => {
  if (!(row.phase === 'error' || row.phase === 'missing_export'
    || (row.phase === 'result' && row.count === 0))) return false;
  const key = [row.client, row.fixture, row.provider, row.requestType].join('\\0');
  return nativeSelectedRoutes.has(key) && nativeZeroRoutes.has(key);
}).map((row) => ({
  client: row.client,
  provider: row.provider,
  fixture: row.fixture,
  requestType: row.requestType,
  observationLayer: 'native_quickjs',
  state: row.phase,
  failureClass: row.phase === 'missing_export' ? 'native_quickjs_missing_export'
    : row.phase === 'error' ? 'native_quickjs_exception'
    : 'native_quickjs_zero_stream',
  failureDomain: 'client_provider_execution_unresolved',
  providerMutationEligible: false,
  category: row.category,
  count: row.count,
  routeMode: 'declared',
  diagnosticOnly: true,
  nativeReaderEvidenceComplete: evidence.complete,
  proofAuthority: false,
  publicationAuthority: false,
  nativePlaybackAuthority: false,
}));
// Official PluginRuntime logs are global within a process. Restrict context
// to an explicitly selected and native-zero provider/fixture, but never claim
// source ownership or permit automatic provider mutation from these lines.
const selectedNativeZeroFixtures = new Set(
  [...nativeZeroRoutes].map((key) => key.split('\\0').slice(0, 3).join('\\0'))
);
const runtimeLogUnattributedObservations = runtimeLogDiagnostics
  .filter((row) => selectedNativeZeroFixtures.has(
    [row.client, row.fixture, row.provider].join('\\0')
  ))
  .map((row) => ({
    ...row, observationLayer:'official_native_runtime_log',
    state:row.phase, failureClass:'native_runtime_'+row.phase,
    diagnosticOnly:true, nativeReaderEvidenceComplete:evidence.complete,
  }));
const observations = [
  ...playerObservations, ...extractionObservations,
  ...systemicExtractionObservations, ...runtimeSentinelObservations,
  ...quickJsUnverifiedObservations,
  ...runtimeLogUnattributedObservations,
];
const providerMap = new Map();
function ensureProviderOutcome(provider) {
  const key = String(provider || '').toLowerCase();
  if (!providerMap.has(key)) {
    providerMap.set(key, {
      provider: key, observed: 0, healthy: 0, failures: 0,
      providerEligibleFailures: 0, clientRuntimeFailures: 0, harnessObservationFailures: 0,
      unresolvedMediaFailures: 0,
      extractionExecutions: 0, extractionHealthy: 0, extractionFailures: 0,
      capabilityProbes: 0, capabilityHealthy: 0, capabilityFailures: 0,
      loadFailures: 0, loadFailureClasses: {}, nativeExecutionTimeouts: 0,
      failureClasses: {}, clients: new Set(), fixtures: new Set(), requestTypes: new Set(),
    });
  }
  return providerMap.get(key);
}
for (const row of playerObservations) {
  const current = ensureProviderOutcome(row.provider);
  current.observed += 1;
  current.clients.add(row.client);
  current.fixtures.add(row.fixture);
  current.requestTypes.add(row.requestType);
  if (row.routeMode === 'capability_probe') {
    current.capabilityProbes += 1;
    if (row.failureClass === 'healthy') current.capabilityHealthy += 1;
    else current.capabilityFailures += 1;
  } else if (row.failureClass === 'healthy') {
    current.healthy += 1;
  } else {
    current.failures += 1;
    if (row.providerMutationEligible) current.providerEligibleFailures += 1;
    else if (row.failureDomain === 'harness_observation') current.harnessObservationFailures += 1;
    else if (row.failureDomain === 'client_runtime') current.clientRuntimeFailures += 1;
    else current.unresolvedMediaFailures += 1;
    current.failureClasses[row.failureClass] = Number(current.failureClasses[row.failureClass] || 0) + 1;
  }
}
for (const row of enabledDeclaredResults) {
  const current = ensureProviderOutcome(row.provider);
  current.extractionExecutions += 1;
  current.clients.add(row.client);
  current.fixtures.add(row.fixture);
  current.requestTypes.add(row.requestType);
  if (row.count > 0) current.extractionHealthy += 1;
  else {
    current.extractionFailures += 1;
    current.failures += 1;
    if (systemicExtractionKeys.has(extractionExecutionKey(row))) {
      current.clientRuntimeFailures += 1;
      current.failureClasses.runtime_contract_drift = Number(current.failureClasses.runtime_contract_drift || 0) + 1;
    } else if (nativeTransportAmbiguityKeys.has(nativeZeroRouteKey(row))) {
      current.clientRuntimeFailures += 1;
      current.failureClasses.native_client_transport_unattributed = Number(
        current.failureClasses.native_client_transport_unattributed || 0
      ) + 1;
    } else {
      current.providerEligibleFailures += 1;
      current.failureClasses.media_extraction_gap = Number(current.failureClasses.media_extraction_gap || 0) + 1;
    }
  }
}
for (const row of runtimeSentinelObservations) {
  const current = ensureProviderOutcome(row.provider);
  current.observed += 1;
  current.failures += 1;
  current.clientRuntimeFailures += 1;
  current.failureClasses.client_runtime_error = Number(current.failureClasses.client_runtime_error || 0) + 1;
  current.clients.add(row.client);
  current.fixtures.add(row.fixture);
  current.requestTypes.add(row.requestType);
}
// A selected, attempted provider with a hard native timeout must remain
// visible in Brain provider outcomes even when there is no FIELD_NATIVE_RESULT,
// no media row and therefore no reader. This is an *unattributed runtime
// diagnostic*, not an extractor or provider-mutation authorization. The
// independent Android-TV feedback ingester retains the same redacted event.
const seenNativeExecution = new Set();
for (const row of nativeExecutionDiagnostics) {
  const key = [row.client, row.provider, row.fixture, row.requestType, row.failureClass].join('\u0000');
  if (seenNativeExecution.has(key)) continue;
  seenNativeExecution.add(key);
  const current = ensureProviderOutcome(row.provider);
  current.observed += 1;
  current.failures += 1;
  current.nativeExecutionTimeouts += 1;
  current.failureClasses.provider_hard_timeout = Number(current.failureClasses.provider_hard_timeout || 0) + 1;
  current.clients.add(row.client);
  current.fixtures.add(row.fixture);
  current.requestTypes.add(row.requestType);
}
for (const issue of providerLoadIssues) {
  const current = ensureProviderOutcome(issue.provider);
  current.loadFailures += 1;
  current.loadFailureClasses[issue.failureClass] = Number(current.loadFailureClasses[issue.failureClass] || 0) + 1;
  current.clients.add(issue.client);
  current.fixtures.add(issue.fixture);
}
const providerOutcomes = [...providerMap.values()].map((row) => ({
  provider: row.provider,
  observed: row.observed,
  healthy: row.healthy,
  failures: row.failures,
  providerEligibleFailures: row.providerEligibleFailures,
  clientRuntimeFailures: row.clientRuntimeFailures,
  harnessObservationFailures: row.harnessObservationFailures,
  unresolvedMediaFailures: row.unresolvedMediaFailures,
  extractionExecutions: row.extractionExecutions,
  extractionHealthy: row.extractionHealthy,
  extractionFailures: row.extractionFailures,
  capabilityProbes: row.capabilityProbes,
  capabilityHealthy: row.capabilityHealthy,
  capabilityFailures: row.capabilityFailures,
  loadFailures: row.loadFailures,
  loadFailureClasses: row.loadFailureClasses,
  nativeExecutionTimeouts: row.nativeExecutionTimeouts,
  failureClasses: row.failureClasses,
  clients: [...row.clients].sort(),
  fixtures: [...row.fixtures].sort(),
  requestTypes: [...row.requestTypes].sort(),
})).sort((a, b) => b.loadFailures - a.loadFailures || b.failures - a.failures || a.provider.localeCompare(b.provider));

const capabilityProbes = capabilityRows.map((row) => ({
  provider: String(row.provider || '').toLowerCase(), client: row.client, fixture: row.fixture,
  requestType: row.requestType, index: row.index,
  state: row.state, healthy: !isReaderFailure(row), failureClass: row.failureClass,
  failureDomain: row.failureDomain, providerMutationEligible: false,
  failureStage: row.failureStage, httpStatus: row.httpStatus,
  durationSeconds: row.durationSeconds,
  promotionEligibleFromReaderAlone: false,
}));

const nativeNodeContextDiagnostics = [...nodeContextRelationByScope.values()]
  .sort((a,b)=>a.provider.localeCompare(b.provider)
    ||a.fixture.localeCompare(b.fixture));
const nativeVisualTemporalDiagnostics = [...visualTemporalByScope.values()]
  .sort((a,b)=>a.provider.localeCompare(b.provider)
    ||a.fixture.localeCompare(b.fixture));
const nativeVisualCrossCaptureDiagnostics = [...visualCrossCaptureByScope.values()]
  .sort((a,b)=>a.provider.localeCompare(b.provider)
    ||a.fixture.localeCompare(b.fixture));
const nativeVisualReuseDiagnostics = [...visualReuseByPair.values()]
  .sort((a, b) => a.provider.localeCompare(b.provider)
    || a.fixtureA.localeCompare(b.fixtureA)
    || a.fixtureB.localeCompare(b.fixtureB));
const nativeProofDebtTasks = collectNativeProofDebts(
  nativeIdentityJoinDiagnostics,nativeVisualReuseDiagnostics,nativeNodeContextDiagnostics,
  256,nativeVisualTemporalDiagnostics,nativeVisualCrossCaptureDiagnostics);
const payload = {
  schemaVersion: 5,
  officialClientSha,
  generatedAt: new Date().toISOString(),
  brainVersion: BRAIN_CONTROL_PLANE_VERSION,
  evidenceComplete: evidence.complete,
  evidenceProblems: evidence.problems,
  evidenceStats: evidence.stats,
  readerObserved: readerRows.length,
  runtimeErrorSentinelObserved: runtimeSentinelObservations.length,
  runtimeErrorSentinelReaderRowsExcluded: runtimeSentinelReaderRows.length,
  readerDeclaredObserved: declaredRows.length,
  readerHealthy: declaredHealthy.length,
  readerFailures: failures.length,
  providerEligibleReaderFailures: providerEligibleFailures.length,
  clientRuntimeReaderFailures: clientRuntimeFailures.length,
  harnessObservationReaderFailures: harnessObservationFailures.length,
  unresolvedMediaReaderFailures: unresolvedMediaFailures.length,
  extractionResultObserved: enabledDeclaredResults.length,
  extractionHealthy: extractionHealthy.length,
  extractionFailures: extractionFailures.length,
  providerExtractionFailures: providerExtractionFailures.length - nativeTransportAmbiguityFailures.length,
  nativeTransportAmbiguityObserved: nativeTransportAmbiguityFailures.length,
  nodePositiveNativeQuickJsZeroObserved: nativeNodePositiveNativeZeroKeys.size,
  clientRuntimeExtractionFailures: systemicExtractionFailures.length,
  systemicExtractionGroupCount: systemicExtraction.systemicGroups.length,
  ignoredDisabledExtractionFailures: ignoredDisabledExtractionFailures.length,
  capabilityResultObserved: capabilityResultRows.length,
  crossClientProviderFailureGroups: crossClientProviderFailures.length,
  capabilityProbeObserved: capabilityRows.length,
  capabilityProbeHealthy: capabilityHealthy.length,
  capabilityProbeFailures: capabilityFailures.length,
  providerLoadObservedFailures: providerLoadObservations.length,
  providerLoadActionableFailures: providerLoadObservations.length,
  appSelectionObserved: appSelectionObservations.length,
  appSelectionFailures: appSelectionIssues.length,
  quickJsDiagnosticObserved: quickJsDiagnostics.length,
  runtimeLogDiagnosticObserved: runtimeLogDiagnostics.length,
  runtimeLogUnattributedObserved: runtimeLogUnattributedObservations.length,
  nativeExecutionDiagnosticObserved: nativeExecutionDiagnostics.length,
  terminalTransportDiagnosticObserved: terminalTransportDiagnostics.length,
  nativeIdentityJoinObserved: nativeIdentityJoinDiagnostics.length,
  nativeTvMedia3TrackDiagnosticObserved: nativeTvMedia3TrackDiagnostics.length,
  nativeTvMedia3TrackUiGapObserved: nativeTvMedia3TrackDiagnostics.filter(
    row=>row.audioUiObserverGap||row.subtitleUiObserverGap).length,
  nativeBuildEnvironmentBlockObserved: nativeBuildEnvironmentBlockDiagnostics.length,
  nativeNodeContextDiagnosticObserved: nativeNodeContextDiagnostics.length,
  nativeNodeContextExactUrlOverlapObserved: nativeNodeContextDiagnostics
    .filter((row)=>row.relation==='overlap_observed').length,
  nativeNodeContextNoExactOverlapObserved: nativeNodeContextDiagnostics
    .filter((row)=>row.relation==='no_exact_overlap').length,
  nativeNodeContextSamePathNoExactUrlObserved: nativeNodeContextDiagnostics
    .filter((row)=>row.relation==='no_exact_overlap'&&row.originPathOverlap>0).length,
  nativeNodeContextDifferentPathNoExactUrlObserved: nativeNodeContextDiagnostics
    .filter((row)=>row.relation==='no_exact_overlap'&&row.originPathOverlap===0).length,
  nativeVisualReuseDiagnosticObserved: nativeVisualReuseDiagnostics.length,
  nativeVisualTemporalDiagnosticObserved: nativeVisualTemporalDiagnostics.length,
  nativeVisualCrossCaptureDiagnosticObserved: nativeVisualCrossCaptureDiagnostics.length,
  nativeVisualReuseSuspected: nativeVisualReuseDiagnostics
    .filter((row) => row.state === 'suspected_cross_work_visual_reuse').length,
  nativeIdentityJoinComplete: nativeIdentityJoinDiagnostics.filter((row)=>row.complete).length,
  nativeIdentityJoinIncomplete: nativeIdentityJoinDiagnostics.filter((row)=>!row.complete).length,
  nativeProofDebtTaskCount: nativeProofDebtTasks.length,
  prePlayerMediaRootTransitionObserved: prePlayerMediaRootTransitions.length,
  prePlayerFetchHostOutcomeObserved: prePlayerFetchHostOutcomes.length,
  quickJsUnverifiedObserved: quickJsUnverifiedObservations.length,
  readerLoadErrorEvidence: brainReaderRows.filter((row) => row.loadDurationMs > 0 || row.loadBytes > 0 || row.httpStatus > 0).length,
  observations,
  extractionHealthyObservations,
  systemicExtractionGroups: systemicExtraction.systemicGroups,
  clientRuntimeExtractionPlans: systemicExtractionPlans,
  nativeTransportAmbiguityPlans: extractionPlans.filter((row) => row.nativeTransportUnattributed === true),
  providerLoadObservations,
  quickJsDiagnostics,
  runtimeLogDiagnostics,
  runtimeLogUnattributedObservations,
  quickJsPromiseControls,
  nativeExecutionDiagnostics,
  terminalTransportDiagnostics,
  nativeIdentityJoinDiagnostics,
  nativeTvMedia3TrackDiagnostics,
  nativeBuildEnvironmentBlockDiagnostics,
  nativeVisualReuseDiagnostics,
  nativeVisualTemporalDiagnostics,
  nativeVisualCrossCaptureDiagnostics,
  nativeNodeContextDiagnostics,
  nativeProofDebtTasks,
  prePlayerMediaRootTransitions,
  prePlayerFetchHostOutcomes,
  sourceScriptShapeDiagnostics,
  quickJsUnverifiedObservations,
  appSelectionObservations,
  appSelectionIssues,
  providerLoadIssues,
  providerOutcomes,
  capabilityProbes,
  plans,
  priorities,
  providerLoadPriorities,
  policy: {
    evidenceUsable: evidence.complete,
    learningAllowed: providerLearningAllowed,
    providerLearningAllowed,
    repairPlanningAllowed: providerLearningAllowed,
    providerMutationRequiresCrossClientConsensus: true,
    clientRuntimeFailureLearningAllowed: false,
    clientRuntimeExtractionLearningAllowed: false,
    coreRuntimeCompatibilityProposalAllowed: evidence.complete && systemicExtractionFailures.length > 0,
    runtimeErrorSentinelLearningAllowed: false,
    repositoryLearningAllowed: evidence.complete && providerLoadObservations.length > 0,
    clientSelectionDiagnosticLearningAllowed: evidence.complete && appSelectionIssues.length > 0,
    quickJsDiagnosticLearningAllowed: quickJsUnverifiedObservations.length > 0,
    quickJsDiagnosticProviderMutationAllowed: false,
    nativeTransportAmbiguityProviderMutationAllowed: false,
    proofDebtTaskProviderMutationAllowed: false,
    nativeBuildEnvironmentBlockProviderMutationAllowed: false,
    nativeBuildEnvironmentBlockPublicationAuthority: false,
    proofDebtTaskPublicationAuthority: false,
    nodeContextDiagnosticProviderMutationAllowed: false,
    nodeContextDiagnosticIdentityAuthority: false,
    visualReuseDiagnosticProviderMutationAllowed: false,
    visualReuseDiagnosticProofAuthority: false,
    nativeTransportDiagnosticLearningAllowed: nativeTransportAmbiguityFailures.length > 0,
    clientSelectionProviderJsMutationAllowed: false,
    providerLoadJsMutationAllowed: false,
    coreOrManifestLoadProposalAllowed: providerLoadIssues.some((row) => row.coreOrManifestProposalAllowed === true),
    capabilityLearningAllowed: false,
    capabilityPromotionRequiresIdentityProof: true,
    disabledProviderExtractionLearningAllowed: false,
    productionWritesAllowed: false,
    publicationAllowed: false,
    requireFreshNativeReaderProofAfterRepair: true,
    nonblockingSmoke,
  },
  privacy: 'No raw URLs, query tokens, cookie values, authorization values or response-header values are persisted.',
};
fs.mkdirSync(path.dirname(outputPath), { recursive: true });
fs.writeFileSync(outputPath, JSON.stringify(payload, null, 2) + '\n');
console.log(
  `FIELD_NATIVE_READER_BRAIN evidence_complete=${payload.evidenceComplete} observed=${payload.readerObserved} ` +
  `declared=${payload.readerDeclaredObserved} healthy=${payload.readerHealthy} failures=${payload.readerFailures} ` +
  `provider_eligible_failures=${payload.providerEligibleReaderFailures} extraction_failures=${payload.extractionFailures} ` +
  `provider_extraction_failures=${payload.providerExtractionFailures} native_transport_ambiguity=${payload.nativeTransportAmbiguityObserved} systemic_extraction_failures=${payload.clientRuntimeExtractionFailures} ` +
  `client_runtime_failures=${payload.clientRuntimeReaderFailures} unresolved_media_failures=${payload.unresolvedMediaReaderFailures} ` +
  `harness_observation_failures=${payload.harnessObservationReaderFailures} runtime_sentinels=${payload.runtimeErrorSentinelObserved} ` +
  `cross_client_provider_groups=${payload.crossClientProviderFailureGroups} ` +
  `provider_load_failures=${payload.providerLoadActionableFailures} app_selection_failures=${payload.appSelectionFailures} quickjs_unverified=${payload.quickJsUnverifiedObserved} quickjs_promise_controls=${quickJsPromiseControls.length} capability_probes=${payload.capabilityProbeObserved} ` +
  `capability_probe_healthy=${payload.capabilityProbeHealthy} capability_probe_failures=${payload.capabilityProbeFailures} ` +
  `priorities=${priorities.length} proof_debts=${nativeProofDebtTasks.length} provider_load_priorities=${providerLoadPriorities.length} provider_outcomes=${providerOutcomes.length} ` +
  `nonblocking_smoke=${nonblockingSmoke}`
);
if (!evidence.complete) {
  for (const problem of evidence.problems.slice(0, 80)) console.log(`FIELD_NATIVE_READER_BRAIN_EVIDENCE_INCOMPLETE ${problem}`);
}
for (const priority of providerLoadPriorities.slice(0, 40)) console.log(`FIELD_NATIVE_READER_BRAIN_LOAD_PRIORITY ${JSON.stringify(priority)}`);
for (const priority of priorities.slice(0, 40)) console.log(`FIELD_NATIVE_READER_BRAIN_PRIORITY ${JSON.stringify(priority)}`);
if (!evidence.complete && !nonblockingSmoke) process.exitCode = 2;