import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const repo = path.resolve(path.dirname(new URL(import.meta.url).pathname), '../..');
const script = path.join(repo, 'engine_v2/scripts/learning-lab.mjs');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'niakvio-learning-test-'));
const out = path.join(tmp, 'out');
const repair = path.join(tmp, 'repair.json');
const previous = path.join(tmp, 'previous.json');
const historical = path.join(tmp, 'historical.json');
const runtimeMemory = path.join(tmp, 'runtime-memory.json');
const portfolio = path.join(tmp, 'portfolio.json');
const overrides = path.join(tmp, 'overrides.json');

write(repair, {
  brain: { plans: { 'published:foo': { providerId: 'foo', failureClass: 'search_gap', signature: 'sig-foo' } } },
  rounds: [{
    attempts: [{ parent_key: 'published:foo', repair_key: 'r1', profile: 'adaptive_runtime_recovery', status: 'generated' }],
    accepted: [],
    rejected: [{ parent_key: 'published:foo', repair_key: 'r1', profile: 'adaptive_runtime_recovery', reason: 'no improvement' }],
  }],
});
const readerMemory = {
  schemaVersion: 1,
  updatedAt: '2026-08-18T00:00:00Z',
  importedOutcomesThisRun: 1,
  entries: [{
    providerId: 'moviesdrive', fixture: 'sinners-2025', failureClass: 'playback_http_access',
    skill: 'global_media_enrichment_v1', attempts: 2, successes: 1, failures: 1, inconclusive: 0,
    consecutiveFailures: 0, lastOutcome: 'accepted', lastReason: 'fresh_native_reader_proof_green', lastSeenAt: '2026-08-18T00:00:00Z',
  }],
  skillStats: [{
    skill: 'global_media_enrichment_v1', attempts: 2, successes: 1, failures: 1, inconclusive: 0,
    provenProviderCount: 1, failedProviderCount: 0, provenProviders: ['moviesdrive'], failedProviders: [], maturity: 'promising',
  }],
  readerBacklog: {
    schemaVersion: 1,
    updatedAt: '2026-08-18T00:00:00Z',
    lastRunId: '12345',
    importedRunIds: ['12345'],
    importedEvidenceIds: ['abc123'],
    openCount: 1,
    resolvedCount: 0,
    externalCandidateOpenCount: 1,
    entries: [{
      id: 'reader-bug-1', client: 'tv', providerId: 'moviesdrive', fixture: 'sinners-2025',
      requestType: 'movie', failureClass: 'playback_http_access', layer: 'playback_transport',
      scope: 'external_or_context', status: 'open', externalCandidate: true, providerJsMutationAllowed: false,
      occurrences: 2, consecutiveFailures: 2, healthyRetests: 0,
      firstSeenAt: '2026-08-18T00:00:00Z', lastSeenAt: '2026-08-18T00:00:00Z', resolvedAt: null,
      lastRunId: '12345', lastOutcome: 'failure', lastReason: 'playback_http_access',
      hypotheses: ['replay-native-request-context'],
    }],
  },
};
write(previous, {
  learnedSkills: {
    'chain_terminal_gap:adaptive_runtime_recovery:family:quick-only': {
      id: 'chain_terminal_gap:adaptive_runtime_recovery:family:quick-only',
      failureClass: 'chain_terminal_gap', profile: 'adaptive_runtime_recovery',
      providers: ['quick-only-provider'], actions: ['replay Quick-only strategy'],
      validated: true, successCount: 1, failureCount: 0, confidence: 1,
      maturity: 'experimental', autoApply: false, sameProviderPositiveProgram: false,
    },
    'search_gap:adaptive_runtime_recovery': {
      id: 'search_gap:adaptive_runtime_recovery',
      failureClass: 'search_gap',
      profile: 'adaptive_runtime_recovery',
      actions: ['apply validated adaptive_runtime_recovery strategy for search_gap'],
      capabilities: ['search', 'routes'],
      providers: ['legacy-provider'],
      successCount: 2,
      failureCount: 0,
      validated: true,
      confidence: 1,
      maturity: 'candidate',
      autoApply: false,
      lastValidatedMode: 'learning',
    },
  },
  experimentMemory: { entries: [{
    providerId: 'quick-only-provider', providerVersion: '*',
    parentArtifactSha256: 'a'.repeat(64), parentAuthority: 'published-exact-current-candidate',
    signature: 'sig-quick-only', failureClass: 'chain_terminal_gap',
    profile: 'adaptive_runtime_recovery', experimentVariant: 1, experimentGeneration: 1,
    attempts: 1, successes: 1, failures: 0, consecutiveFailures: 0, progresses: 0,
    executionObserved: true, lastOutcome: 'accepted',
    lastReason: 'provisional_quick_runtime_improvement',
    lastSeenAt: '2026-12-01T18:10:51Z', lastObservedAt: '2026-12-01T18:10:51Z',
  }, {
    providerId: 'foo', providerVersion: '*', signature: 'sig-foo', failureClass: 'search_gap', profile: 'adaptive_runtime_recovery',
    attempts: 1, successes: 0, failures: 1, consecutiveFailures: 1, lastOutcome: 'rejected', lastReason: 'no improvement', lastSeenAt: '2026-08-16T00:00:00Z',
  }, {
    providerId: 'stale-evolved', providerVersion: '*', signature: 'sig-stale', failureClass: 'chain_terminal_gap',
    profile: 'terminal_transition_graph_v1', experimentVariant: 4, experimentGeneration: 5,
    attempts: 1, successes: 0, failures: 1, consecutiveFailures: 1,
    lastOutcome: 'profile_unavailable', lastReason: 'planned_profile_not_applicable_to_current_bytes',
    lastSeenAt: '2026-08-16T00:00:00Z',
  }, {
    providerId: 'executed-evolved', providerVersion: '*', signature: 'sig-executed', failureClass: 'chain_terminal_gap',
    profile: 'terminal_transition_graph_v1', experimentVariant: 4, experimentGeneration: 5,
    attempts: 1, successes: 0, failures: 1, consecutiveFailures: 1,
    // An actually replayed and rejected child is distinct from a profile
    // unavailable before any candidate bytes were produced.
    lastOutcome: 'rejected', lastReason: 'required_category_playable_proof:anime',
    lastSeenAt: '2026-08-16T00:00:00Z',
    lastObservedAt: '2026-08-16T00:00:00Z', lastObservedRunId: 111,
    executionObserved: true,
    lastExecutionEvidence: {
      streamsReturnedBefore: 0,
      streamsReturnedAfter: 4,
      streamsPlayableBefore: 0,
      streamsPlayableAfter: 0,
      identityContradictionsBefore: 0,
      identityContradictionsAfter: 2,
      explorationReason: 'exploration_request_amplification_without_frontier',
      url: 'https://secret.example/player?token=private',
      headers: { authorization: 'secret' },
      body: 'private evidence body',
    },
  }, {
    providerId: 'generation-then-executed', providerVersion: '*',
    signature: 'sig-generator', failureClass: 'route_proven_gap',
    profile: 'adaptive_runtime_recovery', experimentVariant: 2, experimentGeneration: 1,
    attempts: 1, successes: 0, failures: 1, consecutiveFailures: 1,
    // Legacy contradictory flag must not turn a no-child attempt into proof.
    lastOutcome: 'not_generated', lastReason: 'no child emitted',
    lastSeenAt: '2026-08-16T00:00:00Z', executionObserved: true,
  }] },
  nativeReaderRepairMemory: readerMemory,
  nativeFeedback: { readerRepairAccepted: 3, readerRepairRejected: 2, readerRepairInconclusive: 1 },
});
write(runtimeMemory, {
  schemaVersion: 1,
  entries: [{
    providerId: 'foo',
    providerVersion: '*',
    signature: 'sig-foo',
    failureClass: 'search_gap',
    profile: 'adaptive_runtime_recovery',
    experimentVariant: 4,
    experimentGeneration: 3,
    attempts: 0,
    successes: 0,
    failures: 5,
    consecutiveFailures: 5,
    progresses: 2,
    lastOutcome: 'profile_unavailable',
    lastReason: 'planned_profile_not_applicable_to_current_bytes',
  }, {
    providerId: 'executed-evolved', providerVersion: '*',
    signature: 'sig-executed', failureClass: 'chain_terminal_gap',
    profile: 'terminal_transition_graph_v1', experimentVariant: 4,
    experimentGeneration: 5, attempts: 2, failures: 1,
    consecutiveFailures: 1, successes: 0,
    lastOutcome: 'not_generated', lastReason: 'no executable child',
    lastSeenAt: '2026-11-07T00:00:00Z', executionObserved: false,
  }, {
    providerId: 'generation-then-executed', providerVersion: '*',
    signature: 'sig-generator', failureClass: 'route_proven_gap',
    profile: 'adaptive_runtime_recovery', experimentVariant: 2,
    experimentGeneration: 1, attempts: 2, failures: 1,
    consecutiveFailures: 1, successes: 0,
    lastOutcome: 'rejected', lastReason: 'required_category_playable_proof:movie',
    lastSeenAt: '2026-11-07T00:00:00Z',
    lastObservedAt: '2026-11-07T00:00:00+00:00', lastObservedRunId: 222,
    executionObserved: true,
  }, {
    providerId: 'structure-memory', providerVersion: '*',
    signature: 'sig-structure', failureClass: 'media_extraction_gap',
    profile: 'provider_session_bootstrap_replay_v1',
    experimentVariant: 4, experimentGeneration: 5,
    attempts: 1, failures: 0, consecutiveFailures: 0, successes: 0, progresses: 1,
    lastOutcome: 'exploration_progress_nonpublishable',
    lastReason: 'sandbox_diagnostic_progress:provider-frontier:player,provider-requests',
    lastSeenAt: '2026-11-29T19:40:41.699872+00:00',
    lastObservedAt: '2026-11-29T19:40:41.699872+00:00',
    lastObservedRunId: 46301949306,
    executionObserved: true, causalExerciseObserved: true,
    networkExecutionSummary: {
      providerRequestCount: 54, successfulProviderRequestCount: 54, networkFailureCount: 0,
      statusBuckets: { '2xx': 54, '3xx': 0, '4xx': 0, '5xx': 0, network: 0, secret: 99 },
      methods: ['GET', 'DELETE'], stages: ['content_lookup', 'player', 'credential_theft'],
      deepestStage: 'player', responseKinds: ['html', 'private_blob'],
      successfulPlayerResponseCount: 999,
      playerResponseKinds: ['html', 'private_blob'],
      playerResponseFields: [],
      playerScriptResourceCount: 999, playerInlineFieldCount: 999,
      playerContinuationRequestCount: 999,
      playerContinuationInvocationCount: 999,
      playerContinuationDocumentCount: 999,
      playerContinuationRowExtractedCount: 999,
      playerContinuationOriginRejectedCount: 999,
      playerContinuationFingerprintDuplicateCount: 999,
      playerContinuationUrlDuplicateCount: 999,
      playerContinuationRowExecutedCount: 999,
      playerContinuationExternalScriptCount: 999,
      playerContinuationExternalFetchAcceptedCount: 999,
      playerContinuationExternalLengthRejectedCount: 999,
      playerContinuationExternalTypeRejectedCount: 999,
      playerContinuationExternalHtmlRejectedCount: 999,
      playerContinuationExternalCodeAcceptedCount: 999,
      playerContinuationExternalRowExtractedCount: 999,
      playerContinuationExternalOriginRejectedCount: 999,
      playerContinuationExternalRowExecutedCount: 999,
      playerContinuationExternalDocumentProducedCount: 999,
      playerContinuationExternalRowResponse401Count: 999,
      playerContinuationExternalRowResponse403Count: 999,
      playerContinuationExternalRowResponse404Count: 999,
      playerContinuationExternalRowResponse405Count: 999,
      playerContinuationExternalRowResponse409Count: 999,
      playerContinuationExternalRowResponse422Count: 999,
      playerContinuationExternalRowResponse429Count: 999,
      playerContinuationExternalRowResponse4xxOtherCount: 999,
      playerContinuationExternalRowMethodGetCount: 999,
      playerContinuationExternalRowMethodPostCount: 999,
      playerContinuationExternalRowBodyNoneCount: 999,
      playerContinuationExternalRowBodyJsonCount: 999,
      playerContinuationExternalRowBodyFormCount: 999,
      playerContinuationExternalRowBodyRawCount: 999,
      playerContinuationExternalRowBodyOtherCount: 999,
      playerContinuationExternalRowCookiePresentCount: 999,
      playerContinuationExternalRowCookieAbsentCount: 999,
      playerContinuationExternalRow404PathPlayerRootBareCount: 999,
      playerContinuationExternalRow404PathPlayerRootSingleNumericCount: 999,
      playerContinuationExternalRow404PathPlayerRootSingleIdlikeCount: 999,
      playerContinuationExternalRow404PathPlayerRootSingleSlugCount: 999,
      playerContinuationExternalRow404PathPlayerRootMultiCount: 999,
      playerContinuationExternalRow404PathPlayerNestedCount: 999,
      playerContinuationExternalRow404PathOtherCount: 999,
      playerContinuationExternalRow404QueryPresentCount: 999,
      playerContinuationExternalRow404QueryAbsentCount: 999,
      playerContinuationExternalIntentSensitiveRejectedCount: 999,
      playerContinuationExternalIntentPlayerPathRejectedCount: 999,
      playerContinuationExternalIntentOtherRejectedCount: 999,
      playerContinuationExternalUrlIdentifierCollectedUnresolvedCount: 999,
      playerContinuationExternalUrlIdentifierDeclarationUncollectedCount: 999,
      playerContinuationExternalUrlIdentifierNoDeclarationCount: 999,
      playerContinuationExternalUrlIdentifierRhsIdentifierCount: 999,
      playerContinuationExternalUrlIdentifierRhsMemberCount: 999,
      playerContinuationExternalUrlIdentifierRhsTemplateCount: 999,
      playerContinuationExternalUrlIdentifierRhsConcatCount: 999,
      playerContinuationExternalUrlIdentifierRhsCallCount: 999,
      playerContinuationExternalUrlIdentifierRhsConditionalCount: 999,
      playerContinuationExternalUrlIdentifierRhsOtherCount: 999,
      playerContinuationStatusBuckets: { '2xx': 999, '3xx': 0, '4xx': 7, '5xx': 0, network: 0, secret: 99 },
      playerContinuationResponseKinds: ['html', 'private_blob'],
      externalScriptBootstrapRequestCount: 999,
      externalScriptBootstrapStatusBuckets: { '2xx': 3, '3xx': 0, '4xx': 999, '5xx': 0, network: 0, secret: 99 },
      externalScriptBootstrapResponseKinds: ['javascript', 'private_blob'],
      playerScriptResourceKinds: ['root_relative_url', 'https://secret.example/private.js'],
      playerScriptResourceRoles: ['chunk', 'other_script', 'private_role'],
      playerScriptResourceLocations: ['src_attribute', 'private_location'],
      playerScriptResourceOrigins: ['same_origin', 'https://secret.example'],
      url: 'https://secret.example/player?token=private', body: 'private body',
    },
    networkExecutionDelta: {
      providerRequestDelta: 30, successfulProviderRequestDelta: 30, networkFailureDelta: 0,
      statusBucketDelta: { '2xx': 30, '3xx': 0, '4xx': 0, '5xx': 0, network: 0 },
      newMethods: [], newStages: ['player'], newResponseKinds: [],
      newPlayerResponseFields: [], parentDeepestStage: 'search', candidateDeepestStage: 'player',
      stageRankDelta: 3, stageAdvanced: true,
      successfulPlayerResponseDelta: 999,
      newPlayerResponseKinds: ['html', 'private_blob'],
      playerScriptResourceDelta: 999, playerInlineFieldDelta: 999,
      playerContinuationRequestDelta: 999,
      playerContinuationInvocationDelta: 999,
      playerContinuationDocumentDelta: 999,
      playerContinuationRowExtractedDelta: 999,
      playerContinuationOriginRejectedDelta: 999,
      playerContinuationFingerprintDuplicateDelta: 999,
      playerContinuationUrlDuplicateDelta: 999,
      playerContinuationRowExecutedDelta: -999,
      playerContinuationExternalScriptDelta: 999,
      playerContinuationExternalFetchAcceptedDelta: 999,
      playerContinuationExternalLengthRejectedDelta: 999,
      playerContinuationExternalTypeRejectedDelta: 999,
      playerContinuationExternalHtmlRejectedDelta: 999,
      playerContinuationExternalCodeAcceptedDelta: 999,
      playerContinuationExternalRowExtractedDelta: 999,
      playerContinuationExternalOriginRejectedDelta: 999,
      playerContinuationExternalRowExecutedDelta: 999,
      playerContinuationExternalDocumentProducedDelta: -999,
      playerContinuationExternalRowResponse401Delta: 999,
      playerContinuationExternalRowResponse403Delta: -999,
      playerContinuationExternalRowResponse404Delta: 999,
      playerContinuationExternalRowResponse405Delta: -999,
      playerContinuationExternalRowResponse409Delta: 999,
      playerContinuationExternalRowResponse422Delta: -999,
      playerContinuationExternalRowResponse429Delta: 999,
      playerContinuationExternalRowResponse4xxOtherDelta: -999,
      playerContinuationExternalRowMethodGetDelta: 999,
      playerContinuationExternalRowMethodPostDelta: -999,
      playerContinuationExternalRowBodyNoneDelta: 999,
      playerContinuationExternalRowBodyJsonDelta: -999,
      playerContinuationExternalRowBodyFormDelta: 999,
      playerContinuationExternalRowBodyRawDelta: -999,
      playerContinuationExternalRowBodyOtherDelta: 999,
      playerContinuationExternalRowCookiePresentDelta: -999,
      playerContinuationExternalRowCookieAbsentDelta: 999,
      playerContinuationExternalRow404PathPlayerRootBareDelta: 999,
      playerContinuationExternalRow404PathPlayerRootSingleNumericDelta: 999,
      playerContinuationExternalRow404PathPlayerRootSingleIdlikeDelta: 999,
      playerContinuationExternalRow404PathPlayerRootSingleSlugDelta: 999,
      playerContinuationExternalRow404PathPlayerRootMultiDelta: 999,
      playerContinuationExternalRow404PathPlayerNestedDelta: 999,
      playerContinuationExternalRow404PathOtherDelta: 999,
      playerContinuationExternalRow404QueryPresentDelta: 999,
      playerContinuationExternalRow404QueryAbsentDelta: 999,
      playerContinuationExternalIntentSensitiveRejectedDelta: 999,
      playerContinuationExternalIntentPlayerPathRejectedDelta: 999,
      playerContinuationExternalIntentOtherRejectedDelta: -999,
      playerContinuationExternalUrlIdentifierCollectedUnresolvedDelta: 999,
      playerContinuationExternalUrlIdentifierDeclarationUncollectedDelta: 999,
      playerContinuationExternalUrlIdentifierNoDeclarationDelta: 999,
      playerContinuationExternalUrlIdentifierRhsIdentifierDelta: 999,
      playerContinuationExternalUrlIdentifierRhsMemberDelta: -999,
      playerContinuationExternalUrlIdentifierRhsTemplateDelta: 999,
      playerContinuationExternalUrlIdentifierRhsConcatDelta: 999,
      playerContinuationExternalUrlIdentifierRhsCallDelta: 999,
      playerContinuationExternalUrlIdentifierRhsConditionalDelta: 999,
      playerContinuationExternalUrlIdentifierRhsOtherDelta: 999,
      playerContinuationStatusBucketDelta: { '2xx': 999, '3xx': 0, '4xx': -999, '5xx': 0, network: 0, secret: 99 },
      newPlayerContinuationResponseKinds: ['html', 'private_blob'],
      externalScriptBootstrapRequestDelta: -999,
      externalScriptBootstrapStatusBucketDelta: { '2xx': -999, '3xx': 0, '4xx': 999, '5xx': 0, network: 0, secret: 99 },
      newExternalScriptBootstrapResponseKinds: ['javascript', 'private_blob'],
      newPlayerScriptResourceKinds: ['root_relative_url', 'private_kind'],
      newPlayerScriptResourceRoles: ['chunk', 'other_script', 'private_role'],
      newPlayerScriptResourceLocations: ['src_attribute', 'private_location'],
      newPlayerScriptResourceOrigins: ['same_origin', 'private_origin'],
      url: 'https://secret.example/delta?token=private', body: 'private delta body',
    },
  }, {
    providerId: 'llm-memory', providerVersion: '*',
    signature: 'sig-llm', failureClass: 'variant_coverage_gap',
    profile: 'chain_terminal_extractor_v1',
    llmAdvisorExperimentFingerprint: 'a'.repeat(64),
    llmAdvisorGuidanceKind: 'external-brain-llm',
    llmAdvisorMetaGapGeneration: 0,
    experimentVariant: 1, experimentGeneration: 1,
    attempts: 1, failures: 1, consecutiveFailures: 1, successes: 0,
    lastOutcome: 'rejected', lastReason: 'safety_gate:no_playable_proof',
    lastSeenAt: '2026-11-27T01:00:00Z', executionObserved: true,
    lastExecutionEvidence: {
      streamsReturnedBefore: 1,
      streamsReturnedAfter: 7,
      streamsPlayableBefore: 0,
      streamsPlayableAfter: 0,
      identityContradictionsBefore: 0,
      identityContradictionsAfter: 3,
      explorationReason: 'exploration_request_amplification_without_frontier https://secret.example/private token=secret',
      url: 'https://secret.example/signed?token=private',
      headers: { authorization: 'secret' },
      body: 'private execution body',
    },
    networkExecutionSummary: {
      schemaVersion: 99,
      providerRequestCount: 3,
      successfulProviderRequestCount: 2,
      networkFailureCount: 1,
      statusBuckets: { '2xx': 2, '3xx': 0, '4xx': 0, '5xx': 0, network: 1, secret: 99 },
      methods: ['POST', 'DELETE'],
      stages: ['episode', 'player', 'credential_theft'],
      deepestStage: 'player',
      responseKinds: ['json', 'private_blob'],
      playerResponseFields: [
        'results[].servers[].embed:string',
        'https://secret.example/private:string',
        'results[].poster:secret',
        'results[].token:string',
      ],
      url: 'https://secret.example/signed?token=private',
      headers: { authorization: 'secret' },
      body: 'private body',
      proofAuthority: true,
      publicationAuthority: true,
    },
    networkExecutionDelta: {
      schemaVersion: 99,
      providerRequestDelta: 2,
      successfulProviderRequestDelta: 1,
      networkFailureDelta: -1,
      statusBucketDelta: { '2xx': 1, '3xx': 0, '4xx': 2, '5xx': 0, network: -1, secret: 99 },
      newMethods: ['POST', 'DELETE'],
      newStages: ['player', 'credential_theft'],
      newResponseKinds: ['json', 'private_blob'],
      newPlayerResponseFields: [
        'results[].servers[].embed:string',
        'https://secret.example/private:string',
      ],
      parentDeepestStage: 'episode',
      candidateDeepestStage: 'player',
      stageRankDelta: 1,
      stageAdvanced: true,
      url: 'https://secret.example/delta?token=private',
      headers: { authorization: 'secret' },
      body: 'private delta body',
      proofAuthority: true,
      publicationAuthority: true,
    },
  }, {
    providerId: 'llm-memory', providerVersion: '*',
    signature: 'sig-llm', failureClass: 'variant_coverage_gap',
    profile: 'chain_terminal_extractor_v1',
    llmAdvisorExperimentFingerprint: 'b'.repeat(64),
    llmAdvisorGuidanceKind: 'meta-gap-synthesis',
    llmAdvisorMetaGapGeneration: 1,
    experimentVariant: 1, experimentGeneration: 1,
    attempts: 1, failures: 1, consecutiveFailures: 1, successes: 0,
    lastOutcome: 'rejected', lastReason: 'inferior_to_selected_variant',
    lastSeenAt: '2026-11-27T01:01:00Z', executionObserved: true,
  }],
});
// Cross-runtime telemetry must never reconstitute booleans/fractions as
// executed request counters or turn a malformed observed rank into a zero stall.
const numericPrior = JSON.parse(fs.readFileSync(previous, 'utf8'));
numericPrior.experimentMemory.entries.push({
  providerId: 'malformed-network-memory',
  providerVersion: '*',
  signature: 'sig-numeric-boundary', failureClass: 'media_extraction_gap',
  profile: 'adaptive_runtime_recovery', experimentVariant: 0,
  experimentGeneration: 1, attempts: 1, successes: 0, failures: 1,
  consecutiveFailures: 1, progresses: 0, executionObserved: true,
  lastOutcome: 'rejected', lastReason: 'synthetic_invalid_network_telemetry',
  lastSeenAt: '2026-12-07T20:00:00Z',
  networkExecutionSummary: {
    providerRequestCount: true, successfulProviderRequestCount: 2.5,
    networkFailureCount: 9007199254740992,
    statusBuckets: { '2xx': true, '4xx': 2.5 },
    deepestStage: 'player', stages: ['player'], responseKinds: ['html'],
    successfulPlayerResponseCount: true,
  },
  networkExecutionDelta: {
    providerRequestDelta: 1.5, successfulProviderRequestDelta: true,
    statusBucketDelta: { '2xx': true },
    parentDeepestStage: 'player', candidateDeepestStage: 'player',
    stageRankDelta: 0.5, stageAdvanced: false,
    successfulPlayerResponseDelta: true,
  },
  lastExecutionEvidence: {
    streamsReturnedBefore: true, streamsReturnedAfter: 1.5,
    streamsPlayableAfter: false,
  },
});
write(previous, numericPrior);
write(historical, {
  baseline: { id: 'excel-provider-audit-5.20.63', release: '5.20.63' },
  stats: { unresolvedHighPriority: 1 },
  cases: [{ providerId: 'foo', trainingRole: 'unresolved', priority: 'high', delta: 'persistent_unresolved', sandboxRepair: { failureClasses: ['search_gap'], profilesAttempted: ['adaptive_runtime_recovery'] } }],
});
write(portfolio, {
  observedProviders: 1,
  providers: [{ provider: 'foo', recommendation: 'repair_runtime_or_transport', runtimeErrors: 1, transportFailures: 0, identityContradictions: 0, catalogueCoverageRate: 0.2, score: 10 }],
});
write(overrides, { runtime_repair: { learned_skills: {
  'search_gap:adaptive_runtime_recovery': {
    id: 'search_gap:adaptive_runtime_recovery',
    failureClass: 'search_gap',
    profile: 'adaptive_runtime_recovery',
    actions: ['apply validated adaptive_runtime_recovery strategy for search_gap'],
    capabilities: ['search', 'parser'],
    providers: ['foo'],
    successCount: 3,
    failureCount: 0,
    validated: true,
    confidence: 1,
    maturity: 'trusted',
    autoApply: true,
    lastValidatedMode: 'learning',
  },
} } });

const result = spawnSync(process.execPath, [script,
  '--output-dir', out,
  '--repair-report', repair,
  '--previous-state', previous,
  '--runtime-experiment-memory', runtimeMemory,
  '--historical-training', historical,
  '--provider-portfolio', portfolio,
  '--overrides', overrides,
], { cwd: repo, encoding: 'utf8' });
assert.equal(result.status, 0, result.stderr);
const latest = JSON.parse(fs.readFileSync(path.join(out, 'latest.json'), 'utf8'));
const malformedNumeric = latest.experimentMemory.entries.find(row =>
  row.providerId === 'malformed-network-memory');
assert.ok(malformedNumeric, 'executed synthetic numeric evidence should be retained');
assert.equal(malformedNumeric.networkExecutionSummary.providerRequestCount, 0);
assert.equal(malformedNumeric.networkExecutionSummary.networkFailureCount, 0,
  'unsafe JS numeric integers cannot be treated as measured requests');
assert.equal(malformedNumeric.networkExecutionSummary.successfulProviderRequestCount, 0);
assert.equal(malformedNumeric.networkExecutionSummary.statusBuckets['2xx'], 0);
assert.equal(malformedNumeric.networkExecutionSummary.successfulPlayerResponseCount, 0);
assert.equal(malformedNumeric.networkExecutionDelta.providerRequestDelta, 0);
assert.equal(malformedNumeric.networkExecutionDelta.successfulProviderRequestDelta, 0);
assert.equal(malformedNumeric.networkExecutionDelta.statusBucketDelta['2xx'], 0);
assert.equal(malformedNumeric.networkExecutionDelta.stageRankDelta, null);
assert.equal(malformedNumeric.networkExecutionDelta.successfulPlayerResponseDelta, 0);
assert.equal(malformedNumeric.lastExecutionEvidence.streamsReturnedBefore, 0);
assert.equal(malformedNumeric.lastExecutionEvidence.streamsReturnedAfter, 0);
const demoted = latest.experimentMemory.entries.find((row) => row.providerId === 'quick-only-provider');
assert.ok(demoted, 'real Quick candidate must be preserved as diagnostic evidence');
assert.equal(demoted.successes, 0, 'old Quick 2-stream acceptance must not count as a validated skill success');
assert.equal(demoted.failures, 0);
assert.equal(demoted.progresses, 1);
assert.equal(demoted.lastOutcome, 'provisional_quick_candidate_unverified');
assert.equal(demoted.lastReason, 'quick_candidate_requires_strict_identity_and_native_replay');
assert.equal(Object.values(latest.learnedSkills).some((skill) =>
  (skill.providers || []).includes('quick-only-provider')
  && skill.failureClass === 'chain_terminal_gap'), false,
  'family skill trained solely by provisional Quick success must lose validated authority');
assert.ok(latest.learnedSkills['search_gap:adaptive_runtime_recovery'],
  'legitimate prior validated skill must remain intact');
const entry = latest.experimentMemory.entries.find((row) =>
  row.providerId === 'foo'
  && row.profile === 'adaptive_runtime_recovery'
  && row.experimentVariant === 4
  && row.experimentGeneration === 3
);
assert.ok(entry, 'runtime negative-memory generation entry missing');
assert.equal(entry.failures, 5);
assert.equal(entry.consecutiveFailures, 5);
assert.equal(entry.progresses, 2);
assert.equal(entry.lastOutcome, 'profile_unavailable');
assert.equal(entry.lastReason, 'planned_profile_not_applicable_to_current_bytes');
assert.equal(entry.executionObserved, false);
assert.equal(
  latest.experimentMemory.entries.some((row) => row.providerId === 'stale-evolved'),
  false,
  'legacy unexecuted post-g5 debt must be purged from persistent memory',
);
const executedEvolved = latest.experimentMemory.entries.find((row) => row.providerId === 'executed-evolved');
assert.ok(executedEvolved, 'actually executed evolved-strategy evidence must be retained');
assert.equal(executedEvolved.executionObserved, true);
assert.equal(executedEvolved.lastOutcome, 'rejected');
assert.equal(executedEvolved.lastReason, 'required_category_playable_proof:anime');
assert.equal(executedEvolved.lastObservedAt, '2026-08-16T00:00:00Z');
assert.equal(executedEvolved.lastObservedRunId, 111);
assert.deepEqual(executedEvolved.lastExecutionEvidence, {
  streamsReturnedBefore: 0,
  streamsReturnedAfter: 4,
  streamsPlayableBefore: 0,
  streamsPlayableAfter: 0,
  identityContradictionsBefore: 0,
  identityContradictionsAfter: 2,
  explorationReason: 'exploration_request_amplification_without_frontier',
  proofAuthority: false,
  publicationAuthority: false,
  rawAddressRetained: false,
  headersRetained: false,
  bodyRetained: false,
}, 'later not_generated attempt must not erase executed causal evidence');
assert.equal(executedEvolved.generationAttemptObserved, true,
  'later failed generation must remain recorded without erasing executed rejection');
const laterExecuted = latest.experimentMemory.entries.find(row =>
  row.providerId === 'generation-then-executed');
assert.ok(laterExecuted, 'new executed child must be retained after prior no-child');
assert.equal(laterExecuted.executionObserved, true);
assert.equal(laterExecuted.lastOutcome, 'rejected');
assert.equal(laterExecuted.lastReason, 'required_category_playable_proof:movie');
assert.equal(laterExecuted.lastObservedAt, '2026-11-07T00:00:00+00:00');
assert.equal(laterExecuted.lastObservedRunId, 222);
assert.equal(laterExecuted.generationAttemptObserved, true);
const structureMemory = latest.experimentMemory.entries.find(row => row.providerId === 'structure-memory');
assert.ok(structureMemory, 'player structure observation must survive cross-day Learning memory');
assert.equal(structureMemory.lastObservedAt, '2026-11-29T19:40:41.699872+00:00');
assert.equal(structureMemory.lastObservedRunId, 46301949306);
assert.equal(structureMemory.executionObserved, true);
assert.equal(structureMemory.causalExerciseObserved, true);
assert.deepEqual(structureMemory.networkExecutionSummary, {
  schemaVersion: 1,
  providerRequestCount: 54, successfulProviderRequestCount: 54, networkFailureCount: 0,
  statusBuckets: { '2xx': 54, '3xx': 0, '4xx': 0, '5xx': 0, network: 0 },
  methods: ['GET'], stages: ['content_lookup', 'player'], deepestStage: 'player',
  responseKinds: ['html'], playerResponseFields: [],
  successfulPlayerResponseCount: 256, playerResponseKinds: ['html'],
  playerScriptResourceCount: 256, playerInlineFieldCount: 256,
  playerContinuationRequestCount: 256,
  playerContinuationInvocationCount: 256,
  playerContinuationDocumentCount: 256,
  playerContinuationRowExtractedCount: 256,
  playerContinuationOriginRejectedCount: 256,
  playerContinuationFingerprintDuplicateCount: 256,
  playerContinuationUrlDuplicateCount: 256,
  playerContinuationRowExecutedCount: 256,
  playerContinuationExternalScriptCount: 256,
  playerContinuationExternalFetchAcceptedCount: 256,
  playerContinuationExternalLengthRejectedCount: 256,
  playerContinuationExternalTypeRejectedCount: 256,
  playerContinuationExternalHtmlRejectedCount: 256,
  playerContinuationExternalCodeAcceptedCount: 256,
  playerContinuationExternalRowExtractedCount: 256,
  playerContinuationExternalOriginRejectedCount: 256,
  playerContinuationExternalRowExecutedCount: 256,
  playerContinuationExternalDocumentProducedCount: 256,
  playerContinuationExternalRowResponse401Count: 256,
  playerContinuationExternalRowResponse403Count: 256,
  playerContinuationExternalRowResponse404Count: 256,
  playerContinuationExternalRowResponse405Count: 256,
  playerContinuationExternalRowResponse409Count: 256,
  playerContinuationExternalRowResponse422Count: 256,
  playerContinuationExternalRowResponse429Count: 256,
  playerContinuationExternalRowResponse4xxOtherCount: 256,
  playerContinuationExternalRowMethodGetCount: 256,
  playerContinuationExternalRowMethodPostCount: 256,
  playerContinuationExternalRowBodyNoneCount: 256,
  playerContinuationExternalRowBodyJsonCount: 256,
  playerContinuationExternalRowBodyFormCount: 256,
  playerContinuationExternalRowBodyRawCount: 256,
  playerContinuationExternalRowBodyOtherCount: 256,
  playerContinuationExternalRowCookiePresentCount: 256,
  playerContinuationExternalRowCookieAbsentCount: 256,
  playerContinuationExternalRow404PathPlayerRootBareCount: 256,
  playerContinuationExternalRow404PathPlayerRootSingleNumericCount: 256,
  playerContinuationExternalRow404PathPlayerRootSingleIdlikeCount: 256,
  playerContinuationExternalRow404PathPlayerRootSingleSlugCount: 256,
  playerContinuationExternalRow404PathPlayerRootMultiCount: 256,
  playerContinuationExternalRow404PathPlayerNestedCount: 256,
  playerContinuationExternalRow404PathOtherCount: 256,
  playerContinuationExternalRow404QueryPresentCount: 256,
  playerContinuationExternalRow404QueryAbsentCount: 256,
  playerContinuationExternalIntentSensitiveRejectedCount: 256,
  playerContinuationExternalIntentPlayerPathRejectedCount: 256,
  playerContinuationExternalIntentOtherRejectedCount: 256,
  playerContinuationExternalUrlIdentifierCollectedUnresolvedCount: 256,
  playerContinuationExternalUrlIdentifierDeclarationUncollectedCount: 256,
  playerContinuationExternalUrlIdentifierNoDeclarationCount: 256,
  playerContinuationExternalUrlIdentifierRhsIdentifierCount: 256,
  playerContinuationExternalUrlIdentifierRhsMemberCount: 256,
  playerContinuationExternalUrlIdentifierRhsTemplateCount: 256,
  playerContinuationExternalUrlIdentifierRhsConcatCount: 256,
  playerContinuationExternalUrlIdentifierRhsCallCount: 256,
  playerContinuationExternalUrlIdentifierRhsConditionalCount: 256,
  playerContinuationExternalUrlIdentifierRhsOtherCount: 256,
  playerContinuationStatusBuckets: { '2xx': 256, '3xx': 0, '4xx': 7, '5xx': 0, network: 0 },
  playerContinuationResponseKinds: ['html'],
  externalScriptBootstrapRequestCount: 256,
  externalScriptBootstrapStatusBuckets: { '2xx': 3, '3xx': 0, '4xx': 256, '5xx': 0, network: 0 },
  externalScriptBootstrapResponseKinds: ['javascript'],
  playerScriptResourceKinds: ['root_relative_url'],
  playerScriptResourceRoles: ['chunk', 'other_script'],
  playerScriptResourceLocations: ['src_attribute'],
  playerScriptResourceOrigins: ['same_origin'],
  proofAuthority: false, publicationAuthority: false,
  rawAddressRetained: false, headersRetained: false, bodyRetained: false,
});
assert.deepEqual(structureMemory.networkExecutionDelta, {
  schemaVersion: 1,
  providerRequestDelta: 30, successfulProviderRequestDelta: 30, networkFailureDelta: 0,
  statusBucketDelta: { '2xx': 30, '3xx': 0, '4xx': 0, '5xx': 0, network: 0 },
  newMethods: [], newStages: ['player'], newResponseKinds: [], newPlayerResponseFields: [],
  successfulPlayerResponseDelta: 256, newPlayerResponseKinds: ['html'],
  playerScriptResourceDelta: 256, playerInlineFieldDelta: 256,
  playerContinuationRequestDelta: 256,
  playerContinuationInvocationDelta: 256,
  playerContinuationDocumentDelta: 256,
  playerContinuationRowExtractedDelta: 256,
  playerContinuationOriginRejectedDelta: 256,
  playerContinuationFingerprintDuplicateDelta: 256,
  playerContinuationUrlDuplicateDelta: 256,
  playerContinuationRowExecutedDelta: -256,
  playerContinuationExternalScriptDelta: 256,
  playerContinuationExternalFetchAcceptedDelta: 256,
  playerContinuationExternalLengthRejectedDelta: 256,
  playerContinuationExternalTypeRejectedDelta: 256,
  playerContinuationExternalHtmlRejectedDelta: 256,
  playerContinuationExternalCodeAcceptedDelta: 256,
  playerContinuationExternalRowExtractedDelta: 256,
  playerContinuationExternalOriginRejectedDelta: 256,
  playerContinuationExternalRowExecutedDelta: 256,
  playerContinuationExternalDocumentProducedDelta: -256,
  playerContinuationExternalRowResponse401Delta: 256,
  playerContinuationExternalRowResponse403Delta: -256,
  playerContinuationExternalRowResponse404Delta: 256,
  playerContinuationExternalRowResponse405Delta: -256,
  playerContinuationExternalRowResponse409Delta: 256,
  playerContinuationExternalRowResponse422Delta: -256,
  playerContinuationExternalRowResponse429Delta: 256,
  playerContinuationExternalRowResponse4xxOtherDelta: -256,
  playerContinuationExternalRowMethodGetDelta: 256,
  playerContinuationExternalRowMethodPostDelta: -256,
  playerContinuationExternalRowBodyNoneDelta: 256,
  playerContinuationExternalRowBodyJsonDelta: -256,
  playerContinuationExternalRowBodyFormDelta: 256,
  playerContinuationExternalRowBodyRawDelta: -256,
  playerContinuationExternalRowBodyOtherDelta: 256,
  playerContinuationExternalRowCookiePresentDelta: -256,
  playerContinuationExternalRowCookieAbsentDelta: 256,
  playerContinuationExternalRow404PathPlayerRootBareDelta: 256,
  playerContinuationExternalRow404PathPlayerRootSingleNumericDelta: 256,
  playerContinuationExternalRow404PathPlayerRootSingleIdlikeDelta: 256,
  playerContinuationExternalRow404PathPlayerRootSingleSlugDelta: 256,
  playerContinuationExternalRow404PathPlayerRootMultiDelta: 256,
  playerContinuationExternalRow404PathPlayerNestedDelta: 256,
  playerContinuationExternalRow404PathOtherDelta: 256,
  playerContinuationExternalRow404QueryPresentDelta: 256,
  playerContinuationExternalRow404QueryAbsentDelta: 256,
  playerContinuationExternalIntentSensitiveRejectedDelta: 256,
  playerContinuationExternalIntentPlayerPathRejectedDelta: 256,
  playerContinuationExternalIntentOtherRejectedDelta: -256,
  playerContinuationExternalUrlIdentifierCollectedUnresolvedDelta: 256,
  playerContinuationExternalUrlIdentifierDeclarationUncollectedDelta: 256,
  playerContinuationExternalUrlIdentifierNoDeclarationDelta: 256,
  playerContinuationExternalUrlIdentifierRhsIdentifierDelta: 256,
  playerContinuationExternalUrlIdentifierRhsMemberDelta: -256,
  playerContinuationExternalUrlIdentifierRhsTemplateDelta: 256,
  playerContinuationExternalUrlIdentifierRhsConcatDelta: 256,
  playerContinuationExternalUrlIdentifierRhsCallDelta: 256,
  playerContinuationExternalUrlIdentifierRhsConditionalDelta: 256,
  playerContinuationExternalUrlIdentifierRhsOtherDelta: 256,
  playerContinuationStatusBucketDelta: { '2xx': 256, '3xx': 0, '4xx': -256, '5xx': 0, network: 0 },
  newPlayerContinuationResponseKinds: ['html'],
  externalScriptBootstrapRequestDelta: -256,
  externalScriptBootstrapStatusBucketDelta: { '2xx': -256, '3xx': 0, '4xx': 256, '5xx': 0, network: 0 },
  newExternalScriptBootstrapResponseKinds: ['javascript'],
  newPlayerScriptResourceKinds: ['root_relative_url'],
  newPlayerScriptResourceRoles: ['chunk', 'other_script'],
  newPlayerScriptResourceLocations: ['src_attribute'],
  newPlayerScriptResourceOrigins: ['same_origin'],
  parentDeepestStage: 'search', candidateDeepestStage: 'player',
  stageRankDelta: 3, stageAdvanced: true,
  proofAuthority: false, publicationAuthority: false,
  rawAddressRetained: false, headersRetained: false, bodyRetained: false,
});
assert.equal(JSON.stringify(structureMemory).includes('secret.example'), false);
assert.equal(JSON.stringify(structureMemory).includes('private_'), false);
const llmRows = latest.experimentMemory.entries.filter(row =>
  row.providerId === 'llm-memory'
  && row.profile === 'chain_terminal_extractor_v1'
  && row.experimentVariant === 1
  && row.experimentGeneration === 1
);
assert.equal(llmRows.length, 2, 'distinct LLM experiment fingerprints must not collapse cross-day');
const llmA = llmRows.find(row => row.llmAdvisorExperimentFingerprint === 'a'.repeat(64));
const llmB = llmRows.find(row => row.llmAdvisorExperimentFingerprint === 'b'.repeat(64));
assert.ok(llmA && llmB, 'LLM experiment fingerprints must survive cross-day sanitization');
assert.equal(llmA.llmAdvisorGuidanceKind, 'external-brain-llm');
assert.equal(llmA.llmAdvisorMetaGapGeneration, 0, 'meta-gap generation zero must remain zero');
assert.deepEqual(llmA.networkExecutionSummary, {
  schemaVersion: 1,
  providerRequestCount: 3,
  successfulProviderRequestCount: 2,
  networkFailureCount: 1,
  statusBuckets: { '2xx': 2, '3xx': 0, '4xx': 0, '5xx': 0, network: 1 },
  methods: ['POST'],
  stages: ['episode', 'player'],
  deepestStage: 'player',
  responseKinds: ['json'],
  playerResponseFields: ['results[].servers[].embed:string'],
  proofAuthority: false,
  publicationAuthority: false,
  rawAddressRetained: false,
  headersRetained: false,
  bodyRetained: false,
});
assert.deepEqual(llmA.lastExecutionEvidence, {
  streamsReturnedBefore: 1,
  streamsReturnedAfter: 7,
  streamsPlayableBefore: 0,
  streamsPlayableAfter: 0,
  identityContradictionsBefore: 0,
  identityContradictionsAfter: 3,
  explorationReason: 'exploration_request_amplification_without_frontier <url> credential=<redacted>',
  proofAuthority: false,
  publicationAuthority: false,
  rawAddressRetained: false,
  headersRetained: false,
  bodyRetained: false,
});
assert.deepEqual(llmA.networkExecutionDelta, {
  schemaVersion: 1,
  providerRequestDelta: 2,
  successfulProviderRequestDelta: 1,
  networkFailureDelta: -1,
  statusBucketDelta: { '2xx': 1, '3xx': 0, '4xx': 2, '5xx': 0, network: -1 },
  newMethods: ['POST'],
  newStages: ['player'],
  newResponseKinds: ['json'],
  newPlayerResponseFields: ['results[].servers[].embed:string'],
  parentDeepestStage: 'episode',
  candidateDeepestStage: 'player',
  stageRankDelta: 1,
  stageAdvanced: true,
  proofAuthority: false,
  publicationAuthority: false,
  rawAddressRetained: false,
  headersRetained: false,
  bodyRetained: false,
});
assert.equal(JSON.stringify(llmA).includes('secret.example'), false);
assert.equal(JSON.stringify(llmA).includes('private body'), false);
assert.equal(JSON.stringify(llmA).includes('private delta body'), false);
assert.equal(JSON.stringify(llmA).includes('private execution body'), false);
assert.equal(JSON.stringify(llmA).includes('DELETE'), false);
assert.equal(JSON.stringify(llmA).includes('credential_theft'), false);
assert.equal(JSON.stringify(llmA).includes('private_blob'), false);
assert.equal(llmB.llmAdvisorGuidanceKind, 'meta-gap-synthesis');
assert.equal(llmB.llmAdvisorMetaGapGeneration, 1);
// Runtime ledger is authoritative when available; the repair-report fallback
// must not double-count the same current phase.
assert.equal(
  latest.experimentMemory.entries.filter((row) =>
    row.providerId === 'foo'
    && row.profile === 'adaptive_runtime_recovery'
    && row.experimentVariant === 4
    && row.experimentGeneration === 3
  ).length,
  1,
);
assert.ok(latest.proposals.some((row) => row.type === 'avoid_failed_profile' && row.providerId === 'foo'));
assert.ok(latest.proposals.some((row) => row.type === 'historical_provider_repair_target' && row.providerId === 'foo'));
assert.ok(latest.proposals.some((row) => row.type === 'native_cross_device_repair_target' && row.providerId === 'foo'));
assert.deepEqual(latest.nativeReaderRepairMemory, readerMemory, 'daily Brain learning must preserve repair memory and reader backlog');
assert.equal(latest.nativeReaderRepairMemory.readerBacklog.openCount, 1);
assert.equal(latest.nativeFeedback.readerRepairAccepted, 3);
assert.equal(latest.nativeFeedback.readerRepairRejected, 2);
assert.equal(latest.nativeFeedback.readerRepairInconclusive, 1);
assert.equal(latest.productionWritesAllowed, false);
assert.equal(latest.publicationAllowed, false);
const learned = latest.learnedSkills['search_gap:adaptive_runtime_recovery'];
assert.ok(learned, 'positive learned skill memory missing');
assert.deepEqual(learned.providers.sort(), ['foo', 'legacy-provider']);
assert.equal(learned.successCount, 3);
assert.equal(learned.maturity, 'trusted');
assert.equal(learned.autoApply, false);
assert.ok(learned.capabilities.includes('parser'));
assert.equal(latest.learnedSkillCount, 1);
// Global reader aggregates and per-provider counts are intentionally distinct.
// A targeted Learning run MUST NOT borrow dozens of unrelated reader failures.
const scopedNativeFile = path.join(tmp, 'scoped-reader-summary.json');
write(scopedNativeFile, {
  schemaVersion: 2, nativeReaderFailures: 100,
  readerFailureSignals: [{
    failureClass: 'media_extraction_gap', occurrences: 100,
    providers: ['test-provider', 'other-provider'], clients: ['tv', 'desktop'],
    owner: 'provider_learning',
  }],
  providerReaderFailures: [
    { provider: 'test-provider', occurrences: 2,
      failureClasses: { media_extraction_gap: 2 }, clients: ['tv'],
      owner: 'provider_learning' },
    { provider: 'other-provider', occurrences: 98,
      failureClasses: { media_extraction_gap: 98 }, clients: ['desktop'],
      owner: 'provider_learning' },
  ],
});
function scopedNativeProposal(filter, mutate = undefined) {
  const payload = JSON.parse(fs.readFileSync(scopedNativeFile, 'utf8'));
  if (mutate) mutate(payload);
  const scopeSource = path.join(tmp, `scope-source-${filter || 'global'}.json`);
  const scopeDir = path.join(tmp, `scope-output-${filter || 'global'}`);
  write(scopeSource, payload);
  const cli = [script, '--output-dir', scopeDir,
    '--repair-report', repair, '--overrides', overrides,
    '--native-summary', scopeSource];
  if (filter) cli.push('--provider-filter', filter);
  const ran = spawnSync(process.execPath, cli, { cwd: repo, encoding: 'utf8' });
  assert.equal(ran.status, 0, ran.stderr || ran.stdout);
  const parsed = JSON.parse(fs.readFileSync(path.join(scopeDir, 'latest.json'), 'utf8'));
  assert.equal(parsed.publicationAllowed, false);
  assert.equal(parsed.productionWritesAllowed, false);
  return parsed.proposals.filter((row) => row.type === 'native_reader_failure_class');
}
const scopedGlobal = scopedNativeProposal('');
assert.equal(scopedGlobal.length, 1);
assert.equal(scopedGlobal[0].evidenceCount, 100);
assert.equal(scopedGlobal[0].evidenceScope, 'global-reader-failure');
const scopedTarget = scopedNativeProposal('test-provider');
assert.equal(scopedTarget.length, 1);
assert.equal(scopedTarget[0].evidenceCount, 2);
assert.equal(scopedTarget[0].globalEvidenceCount, 100);
assert.equal(scopedTarget[0].evidenceScope, 'targeted-provider');
assert.equal(scopedTarget[0].priority, 'high');
assert.deepEqual(scopedTarget[0].providers, ['test-provider']);
assert.deepEqual(scopedTarget[0].clients, ['tv']);
const scopedOther = scopedNativeProposal('other-provider');
assert.equal(scopedOther[0].evidenceCount, 98);
assert.equal(scopedOther[0].priority, 'critical');
assert.deepEqual(scopedOther[0].clients, ['desktop']);
assert.deepEqual(scopedNativeProposal('test-provider', (payload) => {
  payload.providerReaderFailures.splice(0, 1);
}), [], 'without exact provider ledger, no targeted failure count is authorized');
assert.deepEqual(scopedNativeProposal('test-provider', (payload) => {
  payload.providerReaderFailures[0].failureClasses.media_extraction_gap = true;
}), [], 'boolean is not a recorded failure count');

// Targeted Learning observations are current-session evidence. Historical
// peer queue entries remain persisted but cannot generate target proposals.
const scopedCohortRepair = path.join(tmp, 'cohort-repair.json');
const scopedCohortQueue = path.join(tmp, 'cohort-queue.json');
const scopedCohortLab = path.join(tmp, 'cohort-lab.json');
write(scopedCohortRepair, { brain: { plans: {
  'published:target-provider': { providerId: 'target-provider', failureClass: 'media_extraction_gap' },
  'published:peer-one': { providerId: 'peer-one', failureClass: 'search_gap' },
  'published:peer-two': { providerId: 'peer-two', failureClass: 'search_gap' },
} }, rounds: [] });
write(scopedCohortQueue, {
  schemaVersion: 1, hiddenFailureProviders: ['target-provider', 'peer-one', 'peer-two'],
  processedThisRun: [],
});
write(scopedCohortLab, { providers: [
  { providerId: 'target-provider', status: 'unresolved', fixtureSlug: 'target-fixture',
    clients: { tv: { verdict: 'runtime_empty', hiddenFailure: true } } },
  { providerId: 'peer-one', status: 'unresolved', fixtureSlug: 'peer-fixture',
    clients: { tv: { verdict: 'runtime_empty', hiddenFailure: true } } },
] });
function runScopedLearning(filter) {
  const suffix = filter || 'all';
  const scopedOutput = path.join(tmp, 'scoped-cohort-' + suffix);
  const cli = [script, '--output-dir', scopedOutput,
    '--repair-report', scopedCohortRepair,
    '--learning-queue-state', scopedCohortQueue,
    '--targeted-lab-summary', scopedCohortLab, '--overrides', overrides];
  if (filter) cli.push('--provider-filter', filter);
  const result = spawnSync(process.execPath, cli, {cwd: repo, encoding: 'utf8'});
  assert.equal(result.status, 0, result.stderr || result.stdout);
  const state = JSON.parse(fs.readFileSync(path.join(scopedOutput, 'latest.json'), 'utf8'));
  assert.equal(state.publicationAllowed, false);
  assert.equal(state.productionWritesAllowed, false);
  return state;
}
const cohortGlobal = runScopedLearning('');
assert.equal(cohortGlobal.unresolvedFailureCounts.search_gap, 2);
assert.equal(cohortGlobal.nativeFeedback.targetedLab.providerCount, 2);
const cohortTarget = runScopedLearning('target-provider');
assert.deepEqual(cohortTarget.unresolvedFailureCounts, {media_extraction_gap: 1});
assert.deepEqual(cohortTarget.nativeFeedback.targetedLab.providers.map((x) => x.providerId), ['target-provider']);
assert.ok(!cohortTarget.proposals.some((x) => x.providerId === 'peer-one' || x.providerId === 'peer-two'));
assert.ok(!cohortTarget.proposals.some((x) => x.type === 'skill_candidate' && x.failureClass === 'search_gap'));
assert.ok(cohortTarget.learningQueue.hiddenFailureProviders.includes('peer-one'), 'global queue retained');
const cohortPeer = runScopedLearning('peer-one');
assert.deepEqual(cohortPeer.unresolvedFailureCounts, {search_gap: 1});
assert.deepEqual(cohortPeer.nativeFeedback.targetedLab.providers.map((x) => x.providerId), ['peer-one']);
assert.ok(!cohortPeer.proposals.some((x) => x.providerId === 'target-provider'));

console.log('learning lab positive/negative memory, native-reader-memory and backlog preservation tests passed');

function write(file, value) {
  fs.writeFileSync(file, JSON.stringify(value, null, 2) + '\n');
}
