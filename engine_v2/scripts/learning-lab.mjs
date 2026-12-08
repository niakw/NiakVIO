#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import { REPAIR_RECIPES } from '../src/repair-brain.mjs';
import { retainBoundedBrainExperiments } from '../src/brain-negative-memory-retention.mjs';
import { postExhaustionStrategyProfiles } from '../src/strategy-fingerprint.mjs';

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), '../..');
const POST_EXHAUSTION_STRATEGY_PROFILES = postExhaustionStrategyProfiles(
  fs.readFileSync(path.join(root, 'scripts/brain_repair_runtime.py'), 'utf8'),
);
if (POST_EXHAUSTION_STRATEGY_PROFILES.size === 0) {
  throw new Error('Brain post-exhaustion strategy registry unavailable');
}
const args = process.argv.slice(2);
const outputDir = resolveArg('--output-dir', path.join(root, 'engine_v2/learning'));
const repairPath = resolveArg('--repair-report', path.join(root, 'repair-report.json'));
const historicalPath = optionalArg('--historical-training');
const previousPath = optionalArg('--previous-state');
const runtimeExperimentPath = optionalArg('--runtime-experiment-memory');
const nativeSummaryPath = optionalArg('--native-summary');
const targetedLabPath = optionalArg('--targeted-lab-summary');
const portfolioPath = optionalArg('--provider-portfolio');
const queueStatePath = optionalArg('--learning-queue-state');
const providerFilterRaw = arg('--provider-filter');
const overridesPath = resolveArg('--overrides', path.join(root, 'provider-overrides.json'));
fs.mkdirSync(outputDir, { recursive: true });

const overrides = readJson(overridesPath, {});
const repair = readJson(repairPath, {});
const targetedLab = targetedLabPath
  ? readJson(targetedLabPath, {})
  : (isRecord(repair.targetedLab) ? repair.targetedLab : {});
const allTargetedLabs = Array.isArray(targetedLab.providers)
  ? targetedLab.providers.filter(isRecord)
  : (targetedLab.providerId ? [targetedLab] : []);
const diagnostics = readJson(path.join(root, 'diagnostics-report.json'), {});
const policy = readJson(path.join(root, 'engine_v2/config/brain-policy.json'), {});
const previous = previousPath ? readJson(previousPath, {}) : {};
const runtimeExperimentMemory = runtimeExperimentPath ? readJson(runtimeExperimentPath, {}) : {};
const previousReaderMemory = isRecord(previous.nativeReaderRepairMemory) ? previous.nativeReaderRepairMemory : null;
const previousNativeFeedback = isRecord(previous.nativeFeedback) ? previous.nativeFeedback : {};
const historical = historicalPath ? readJson(historicalPath, {}) : {};
const nativeSummary = nativeSummaryPath ? readJson(nativeSummaryPath, {}) : {};
const portfolio = portfolioPath ? readJson(portfolioPath, {}) : {};
const queueState = queueStatePath ? readJson(queueStatePath, {}) : {};
const activeProviderFilter = new Set(
  String(providerFilterRaw || '')
    .split(',')
    .map((value) => value.trim().toLowerCase().replaceAll('_', '-'))
    .filter(Boolean)
);
const providerInScope = (value) => (
  activeProviderFilter.size === 0
  || activeProviderFilter.has(String(value || '').trim().toLowerCase().replaceAll('_', '-'))
);
// A targeted session can read global/persisted Lab observations, but only
// selected providers may create proposals or active-session summary evidence.
// The complete learning queue and experiment memory remain durable.
const targetedLabs = allTargetedLabs.filter((row) => providerInScope(row?.providerId));
const currentSkills = overrides.runtime_repair?.learned_skills ?? {};
const learnedSkills = mergeLearnedSkills(previous.learnedSkills, currentSkills);
const plans = repair.brain?.plans ?? {};
// Match Learning's durable capacity to the production Brain memory budget.
// Clamp input to preserve a bounded privacy/artifact contract at 800 hubs.
const configuredMemory = Number(policy.learningLab?.memoryMaxEntries || policy.production?.negativeExperimentMemory?.maxEntries || 1000);
const maxMemory = Number.isFinite(configuredMemory) ? Math.max(1, Math.min(20000, Math.trunc(configuredMemory))) : 1000;
const repeatedThreshold = Number(policy.learningLab?.maxRepeatedFailedProfile || 2);

const counts = new Map();
for (const [planKey, row] of Object.entries(plans)) {
  const match = /^(?:published(?:-v[0-9]+)?|provider):([a-z0-9][a-z0-9_-]{0,127})$/i.exec(planKey);
  const planProvider = String(
    row?.providerId || row?.canonicalId || row?.canonical_id
    || row?.upstream_id || (match ? match[1] : '')
  ).trim();
  // Never create a target-family skill from an unrelated plan. Unknown
  // providers are intentionally ineligible when a target filter is present.
  if (activeProviderFilter.size && (!planProvider || !providerInScope(planProvider))) continue;
  const failureClass = String(row?.failureClass ?? 'unknown_failure');
  if (failureClass === 'healthy') continue;
  counts.set(failureClass, (counts.get(failureClass) ?? 0) + 1);
}
const trustedByFailure = new Map();
for (const skill of Object.values(learnedSkills)) {
  if (!skill || skill.autoApply !== true) continue;
  const key = String(skill.failureClass ?? skill.failure_class ?? 'unknown_failure');
  trustedByFailure.set(key, (trustedByFailure.get(key) ?? 0) + 1);
}

const experimentMemory = mergeExperimentMemory(
  previous.experimentMemory,
  runtimeExperimentMemory,
  repair,
  plans,
  maxMemory,
);
const retiredProvisionalSkills = retireProvisionalOnlyFamilySkills(learnedSkills, experimentMemory);
if (retiredProvisionalSkills.length) {
  trustedByFailure.clear();
  for (const skill of Object.values(learnedSkills)) {
    if (!skill || skill.autoApply !== true) continue;
    const family = String(skill.failureClass ?? skill.failure_class ?? 'unknown_failure');
    trustedByFailure.set(family, (trustedByFailure.get(family) ?? 0) + 1);
  }
  console.log(`FIELD_BRAIN_PROVISIONAL_SKILL_RETIRED count=${retiredProvisionalSkills.length} proof_authority=false publication=false`);
}

const learningQueue = mergeLearningQueue(previous.learningQueue, queueState);
const proposals = [];
for (const [failureClass, count] of [...counts.entries()].sort((a, b) => b[1] - a[1])) {
  const recipes = REPAIR_RECIPES[failureClass] ?? REPAIR_RECIPES.unknown_failure;
  if (count >= 2 && (trustedByFailure.get(failureClass) ?? 0) === 0) {
    proposals.push({
      type: 'skill_candidate', priority: count >= 5 ? 'high' : 'medium', failureClass, evidenceCount: count,
      proposedSkill: {
        id: `learning-${failureClass}`,
        compose: recipes.map((row) => row.id).slice(0, 3),
        capabilities: [...new Set(recipes.flatMap((row) => row.capabilities ?? []))],
        execution: 'sandbox_only_until_cross-provider-proof',
      },
      reason: 'Repeated unresolved failure class without a trusted reusable skill.',
    });
  }
}

for (const row of experimentMemory.entries
  .filter((entry) => entry.successes === 0 && entry.consecutiveFailures >= repeatedThreshold)
  .filter((entry) => providerInScope(entry.providerId))
  .slice(0, 80)) {
  proposals.push({
    type: 'avoid_failed_profile',
    priority: row.consecutiveFailures >= repeatedThreshold + 1 ? 'high' : 'medium',
    providerId: row.providerId,
    failureClass: row.failureClass,
    profile: row.profile,
    signature: row.signature,
    evidenceCount: row.failures,
    reason: `The same sandbox profile failed ${row.consecutiveFailures} consecutive time(s) for this provider/signature. Collect different evidence or use another repair hypothesis before retrying it.`,
  });
}

const historicalTargets = (historical.cases || [])
  .filter((item) => item && item.trainingRole === 'unresolved' && ['critical', 'high'].includes(item.priority))
  .filter((item) => providerInScope(item.providerId))
  .sort((a, b) => priorityScore(b.priority) - priorityScore(a.priority) || String(a.providerId).localeCompare(String(b.providerId)))
  .slice(0, 160)
  .map((row) => ({ providerId: String(row.providerId || '').toLowerCase(), priority: row.priority, delta: row.delta }));
for (const target of historicalTargets.slice(0, 80)) {
  const source = (historical.cases || []).find((row) => String(row?.providerId || '').toLowerCase() === target.providerId) || {};
  proposals.push({
    type: 'historical_provider_repair_target', priority: target.priority, providerId: target.providerId,
    historicalDelta: target.delta,
    failureClasses: source.sandboxRepair?.failureClasses ?? source.current?.failureClasses ?? [],
    attemptedProfiles: source.sandboxRepair?.profilesAttempted ?? [],
    reason: target.delta === 'regressed'
      ? 'Provider had stronger evidence in the 5.20.63 audit baseline and is now a regression target.'
      : 'Provider remains unresolved after current sandbox diagnosis/repair attempts.',
  });
}

const nativeRepairTargets = (portfolio.providers || [])
  .filter((item) => item && providerInScope(item.provider))
  .filter((item) => item.recommendation === 'repair_runtime_or_transport')
  .sort((a, b) => Number(b.score || 0) - Number(a.score || 0))
  .map((row) => String(row.provider || '').toLowerCase()).filter(Boolean).slice(0, 200);
for (const row of (portfolio.providers || [])
  .filter((item) => item && providerInScope(item.provider))
  .filter((item) => ['repair_runtime_or_transport', 'quarantine_unsafe'].includes(item.recommendation))
  .sort((a, b) => Number(b.score || 0) - Number(a.score || 0)).slice(0, 80)) {
  proposals.push({
    type: row.recommendation === 'quarantine_unsafe' ? 'native_safety_target' : 'native_cross_device_repair_target',
    priority: row.recommendation === 'quarantine_unsafe' ? 'critical' : 'high',
    providerId: String(row.provider || '').toLowerCase(),
    runtimeErrors: Number(row.runtimeErrors || 0), transportFailures: Number(row.transportFailures || 0),
    identityContradictions: Number(row.identityContradictions || 0), catalogueCoverageRate: Number(row.catalogueCoverageRate || 0),
    reason: row.recommendation === 'quarantine_unsafe'
      ? 'Official native-client corpus observed an identity contradiction; keep safety gating until new proof exists.'
      : 'Official native-client corpus observed a runtime/transport defect that should feed the next sandbox repair cycle.',
  });
}

// Reader evidence has precedence over generic transport labels because it is
// the closest observation to what a human sees after pressing Play on the OS.
// readerFailureSignals is a GLOBAL per-class aggregate. Its provider list is
// truncated (24); filtering that list without recalculating occurrences falsely
// assigns other providers' thousands of failures to one targeted provider.
// Derive exact target counts from the full providerReaderFailures ledger. If
// missing or malformed, refuse to claim target-specific evidence.
const readerSignals = Array.isArray(nativeSummary.readerFailureSignals) ? nativeSummary.readerFailureSignals : [];
const allProviderReaderFailures = Array.isArray(nativeSummary.providerReaderFailures)
  ? nativeSummary.providerReaderFailures : [];
for (const rawRow of readerSignals) {
  if (rawRow?.owner && rawRow.owner !== 'provider_learning') continue;
  const failureClass = String(rawRow?.failureClass || 'unknown_failure');
  const globalCount = exactIntegerTelemetry(rawRow?.occurrences);
  if (globalCount === null || globalCount <= 0) continue;
  let scopedCount = globalCount;
  let scopedProviders = Array.isArray(rawRow?.providers) ? rawRow.providers.slice(0, 24) : [];
  let scopedClients = Array.isArray(rawRow?.clients) ? rawRow.clients.slice(0, 8) : [];
  if (activeProviderFilter.size) {
    scopedCount = 0;
    scopedProviders = [];
    const clients = new Set();
    const seenProviders = new Set();
    for (const rawProvider of allProviderReaderFailures) {
      const provider = String(rawProvider?.provider || '').trim().toLowerCase().replaceAll('_', '-');
      if (!provider || !providerInScope(provider) || seenProviders.has(provider)
          || (rawProvider?.owner && rawProvider.owner !== 'provider_learning')) continue;
      const classes = isRecord(rawProvider?.failureClasses) ? rawProvider.failureClasses : {};
      const count = exactIntegerTelemetry(classes[failureClass]);
      if (count === null || count <= 0) continue;
      seenProviders.add(provider);
      scopedProviders.push(provider);
      scopedCount += count;
      for (const client of Array.isArray(rawProvider?.clients) ? rawProvider.clients : []) {
        const label = String(client || '').trim().toLowerCase();
        if (label && label.length <= 32 && clients.size < 8) clients.add(label);
      }
    }
    // A provider omitted from the capped global provider list can still be
    // qualified by its full ledger row. Inconsistent source counts fail closed.
    if (!scopedProviders.length || scopedCount > globalCount) continue;
    scopedClients = [...clients].sort();
  }
  const recipes = REPAIR_RECIPES[failureClass] ?? REPAIR_RECIPES.unknown_failure;
  const targeted = activeProviderFilter.size > 0;
  proposals.push({
    type: 'native_reader_failure_class',
    priority: scopedCount >= 5 ? 'critical' : 'high',
    failureClass,
    evidenceCount: scopedCount,
    globalEvidenceCount: globalCount,
    evidenceScope: targeted ? 'targeted-provider' : 'global-reader-failure',
    providers: scopedProviders.slice(0, 24),
    clients: scopedClients.slice(0, 8),
    proposedSkill: {
      id: `native-reader-${failureClass}`,
      compose: recipes.map((recipe) => recipe.id).slice(0, 3),
      capabilities: [...new Set(recipes.flatMap((recipe) => recipe.capabilities ?? []))],
      execution: 'targeted_native_reader_then_sandbox',
    },
    reason: `Official native readers observed ${scopedCount} ${failureClass} failure(s) ${targeted ? 'for selected providers' : 'across providers'} (global=${globalCount}). Prefer reader-causal repair before generic provider mutation.`,
  });
}

const providerReaderFailures = (Array.isArray(nativeSummary.providerReaderFailures) ? nativeSummary.providerReaderFailures : [])
  .filter((row) => providerInScope(row?.provider));
for (const row of providerReaderFailures.slice(0, 120)) {
  const classes = isRecord(row?.failureClasses) ? row.failureClasses : {};
  const dominant = Object.entries(classes).sort((a, b) => Number(b[1]) - Number(a[1]))[0]?.[0] || 'unknown_failure';
  proposals.push({
    type: 'native_reader_provider_target',
    priority: dominant === 'short_media' || dominant === 'playback_http_access' ? 'critical' : 'high',
    providerId: String(row?.provider || '').toLowerCase(),
    failureClass: dominant,
    evidenceCount: Number(row?.occurrences || 0),
    readerFailureClasses: classes,
    clients: Array.isArray(row?.clients) ? row.clients.slice(0, 8) : [],
    fixtures: Array.isArray(row?.fixtures) ? row.fixtures.slice(0, 16) : [],
    reason: `Native player failure for this provider is causally classified as ${dominant}; retest the same provider/fixture/reader before broad repair.`,
  });
}

const repeatedReaderFailures = (Array.isArray(nativeSummary.engineSignals?.repeatedReaderFailures)
  ? nativeSummary.engineSignals.repeatedReaderFailures : [])
  .filter((row) => providerInScope(row?.provider));
for (const row of repeatedReaderFailures.slice(0, 80)) {
  proposals.push({
    type: 'native_reader_repeated_signature', priority: 'critical',
    providerId: String(row?.provider || '').toLowerCase(), failureClass: String(row?.failureClass || 'unknown_failure'),
    evidenceCount: Number(row?.occurrences || 0),
    reason: 'The same native-reader causal failure repeated. Stop generic retries; use the matching Brain v4 recipe and require a fresh reader proof before acceptance.',
  });
}

for (const labRow of targetedLabs) {
  const clientRows = isRecord(labRow.clients) ? Object.values(labRow.clients).filter(isRecord) : [];
  const playable = clientRows.length > 0 && clientRows.every((row) => String(row.verdict || '') === 'playable' && row.hiddenFailure !== true);
  const contradiction = clientRows.some((row) => String(row.identityStatus || '') === 'contradiction' || Number(row.identityContradictions || 0) > 0);
  const hiddenFailure = clientRows.some((row) => row.hiddenFailure === true);
  proposals.push({
    type: hiddenFailure ? 'hidden_failure_discovered_by_learning' : 'targeted_provider_lab_observation',
    priority: contradiction ? 'critical' : (playable ? 'low' : 'high'),
    providerId: String(labRow.providerId || '').toLowerCase(),
    failureClass: contradiction ? 'identity_mismatch' : (playable ? 'targeted_lab_playable' : 'targeted_lab_unresolved'),
    fixtures: labRow.fixtureSlug ? [String(labRow.fixtureSlug)] : [],
    clients: isRecord(labRow.clients) ? Object.keys(labRow.clients).slice(0, 8) : [],
    reason: contradiction
      ? 'Independent Learning Lab observed a media-identity contradiction across the sandbox candidate.'
      : (hiddenFailure
        ? 'Learning found a stream/device failure that the Core sample may not expose; keep rotating fixtures, clients and stream positions.'
        : (playable
          ? 'Independent multi-device Learning Lab obtained playable evidence for the sandbox candidate.'
          : 'Independent Learning Lab did not obtain complete playable proof; retain the observation for another hypothesis.')),
  });
}

const unknown = counts.get('unknown_failure') ?? 0;
if (unknown >= 3) proposals.push({
  type: 'instrumentation_proposal', priority: 'high', target: 'evidence pipeline',
  reason: `${unknown} unresolved observations still lack a causal stage classification.`,
  proposal: 'Add stage evidence before adding another repair mutation; never use a generic provider fallback as diagnosis.',
});
for (const providerId of learningQueue.hiddenFailureProviders || []) {
  if (!providerInScope(providerId)) continue;
  proposals.push({
    type: 'hidden_failure_discovered_by_learning',
    priority: 'high',
    providerId,
    reason: 'Learning Lab found a stream/device failure that was not visible in the Core provider status.',
    proposal: 'Treat Core status as a hypothesis, retain this provider in the Learning queue, rotate fixture/device evidence and investigate the causal layer before proposing a production change.',
  });
}

const drift = counts.get('runtime_contract_drift') ?? 0;
if (drift > 0) proposals.push({
  type: 'core_proposal', priority: 'high', target: 'runtime contract adapter',
  reason: `${drift} runtime-contract drift observation(s).`,
  proposal: 'Re-audit official Nuvio device contracts and propose a core adapter change; production core remains immutable until reviewed.',
});

const payload = {
  schemaVersion: 5,
  generatedAt: new Date().toISOString(),
  brain: policy.identity ?? { name: 'NiakVIO Brain' },
  mode: 'learning_lab',
  publicationAllowed: false,
  productionWritesAllowed: false,
  sandboxExecutedProviders: true,
  proposals: dedupeProposals(proposals),
  learnedSkills,
  learnedSkillCount: Object.keys(learnedSkills).length,
  unresolvedFailureCounts: Object.fromEntries(counts),
  diagnosticsAvailable: Boolean(Object.keys(diagnostics).length),
  experimentMemory,
  learningQueue,
  nativeReaderRepairMemory: previousReaderMemory,
  historicalTraining: { baseline: historical.baseline ?? null, stats: historical.stats ?? {}, targets: historicalTargets },
  nativeFeedback: {
    providersObserved: Number(nativeSummary.providersObserved || portfolio.observedProviders || 0),
    executions: Number(nativeSummary.executions || 0),
    contradictions: Number(nativeSummary.contradictions || 0),
    transportFailures: Number(nativeSummary.transportFailures || 0),
    nativeReaderObserved: Number(nativeSummary.nativeReaderObserved || 0),
    nativeReaderFailures: Number(nativeSummary.nativeReaderFailures || 0),
    readerFailureClasses: isRecord(nativeSummary.readerFailureClasses) ? nativeSummary.readerFailureClasses : {},
    runtimeErrors: Number(nativeSummary.runtimeErrors || 0),
    readerRepairAccepted: nonNegative(previousNativeFeedback.readerRepairAccepted),
    readerRepairRejected: nonNegative(previousNativeFeedback.readerRepairRejected),
    readerRepairInconclusive: nonNegative(previousNativeFeedback.readerRepairInconclusive),
    repairPriorityProviders: [...new Set([
      ...nativeRepairTargets,
      ...providerReaderFailures.map((row) => String(row?.provider || '').toLowerCase()).filter(Boolean),
    ])].slice(0, 240),
    targetedLab: targetedLabs.length ? {
      status: targetedLabs.length > 1 ? 'multi_provider' : String(targetedLabs[0]?.status || '').slice(0, 32),
      providerId: String(targetedLabs.at(-1)?.providerId || '').toLowerCase().slice(0, 128),
      providers: targetedLabs.slice(0, 96),
      providerCount: targetedLabs.length,
    } : null,
  },
  activeProviderFilter: [...activeProviderFilter],
  privacy: 'No raw URLs, tokens, header values, cookies, private notes or spreadsheet text are copied into persistent Brain learning state.',
};

fs.writeFileSync(path.join(outputDir, 'latest.json'), JSON.stringify(payload, null, 2) + '\n');
fs.writeFileSync(path.join(outputDir, 'latest.md'), renderMarkdown(payload));
console.log(`FIELD_BRAIN_LEARNING proposals=${payload.proposals.length} skills=${payload.learnedSkillCount} memory=${payload.experimentMemory.entries.length} historical_high=${Number(payload.historicalTraining.stats?.unresolvedHighPriority || 0)} native_repair=${payload.nativeFeedback.repairPriorityProviders.length} reader_failures=${payload.nativeFeedback.nativeReaderFailures} targeted_lab=${payload.nativeFeedback.targetedLab?.status || 'none'} active_filter=${payload.activeProviderFilter.length}`);

function retireProvisionalOnlyFamilySkills(skills, memory) {
  // A Quick-only 0->N probe was historically recorded with successes=1 and
  // validated=true. Such a family skill has no independently replayed/decoded
  // identity proof and must not train or steer sibling providers.
  const entries = Array.isArray(memory?.entries) ? memory.entries : [];
  const keyOf = (r) => [
    String(r.providerId || '').toLowerCase(),
    String(r.failureClass || '').toLowerCase(),
    String(r.profile || '').toLowerCase(),
  ].join('::');
  const provisional = new Set(entries
    .filter((r) => r.lastOutcome === 'provisional_quick_candidate_unverified')
    .map(keyOf));
  const durable = new Set(entries
    .filter((r) => nonNegative(r.successes) > 0
      && r.lastOutcome === 'accepted'
      && !String(r.lastReason || '').startsWith('provisional_quick_'))
    .map(keyOf));
  const removed = [];
  for (const [id, skill] of Object.entries(skills)) {
    if (!id.includes(':family:') || !isRecord(skill)
      || skill.sameProviderPositiveProgram === true
      || Object.keys(recordValue(skill.positiveProgramFingerprintsByProvider)).length) continue;
    const providers = Array.isArray(skill.providers) ? skill.providers : [];
    // Preserve independently attested other-provider successes. A skill whose
    // sole positive provider was Quick-only has zero verified source evidence.
    if (providers.length !== 1) continue;
    const key = [String(providers[0]).toLowerCase(),
      String(skill.failureClass || '').toLowerCase(),
      String(skill.profile || '').toLowerCase()].join('::');
    if (!provisional.has(key) || durable.has(key)) continue;
    removed.push(id);
    delete skills[id];
  }
  return removed;
}


function mergeLearnedSkills(previousSkills, currentSkills) {
  const out = {};
  for (const source of [previousSkills, currentSkills]) {
    if (!isRecord(source)) continue;
    for (const [key, raw] of Object.entries(source)) {
      const skill = sanitizeLearnedSkill(raw);
      if (!skill) continue;
      const id = String(key || skill.id).slice(0, 192);
      const existing = out[id];
      if (!existing) {
        out[id] = skill;
        continue;
      }
      const providers = [...new Set([...(existing.providers || []), ...(skill.providers || [])])].slice(0, 96);
      const signatures = [...new Set([...(existing.signatures || []), ...(skill.signatures || [])])].slice(0, 96);
      const capabilityStrategies = [...new Set([...(existing.capabilityStrategies || []), ...(skill.capabilityStrategies || [])])].slice(0, 24);
      const observedPipelineStages = [...new Set([...(existing.observedPipelineStages || []), ...(skill.observedPipelineStages || [])])].slice(0, 24);
      const successCount = Math.max(nonNegative(existing.successCount), nonNegative(skill.successCount));
      const failureCount = Math.max(nonNegative(existing.failureCount), nonNegative(skill.failureCount));
      const confidence = successCount / Math.max(1, successCount + failureCount);
      const maturityPolicy = recordValue(policy.skillMaturity);
      const trusted = (
        successCount >= nonNegative(maturityPolicy.trustedSuccesses || 3)
        && providers.length >= nonNegative(maturityPolicy.trustedProviders || 2)
        && confidence >= Number(maturityPolicy.minimumConfidence || 0.8)
      );
      const maturity = trusted
        ? 'trusted'
        : successCount >= nonNegative(maturityPolicy.candidateSuccesses || 2)
          ? 'candidate'
          : 'experimental';
      out[id] = {
        ...existing,
        ...skill,
        providers,
        signatures,
        capabilityStrategies,
        observedPipelineStages,
        sameProviderPositiveProgram: existing.sameProviderPositiveProgram === true || skill.sameProviderPositiveProgram === true,
        positiveProgramFingerprintsByProvider: {
          ...recordValue(existing.positiveProgramFingerprintsByProvider),
          ...recordValue(skill.positiveProgramFingerprintsByProvider),
        },
        successCount,
        failureCount,
        confidence,
        maturity,
        autoApply: false,
      };
    }
  }
  return Object.fromEntries(Object.entries(out).slice(0, 400));
}

function sanitizeLearnedSkill(raw) {
  if (!isRecord(raw) || raw.validated !== true) return null;
  const id = sanitizeReason(raw.id || '').slice(0, 160);
  const failureClass = sanitizeReason(raw.failureClass || raw.failure_class || '').slice(0, 96);
  const profile = sanitizeReason(raw.profile || '').slice(0, 96);
  if (!id || !failureClass || !profile) return null;
  const maturity = ['experimental', 'candidate', 'trusted'].includes(String(raw.maturity))
    ? String(raw.maturity) : 'experimental';
  const confidence = Math.max(0, Math.min(1, Number(raw.confidence || 0)));
  return {
    id,
    failureClass,
    profile,
    actions: (Array.isArray(raw.actions) ? raw.actions : []).map((v) => sanitizeReason(v).slice(0, 240)).filter(Boolean).slice(0, 12),
    capabilities: [...new Set((Array.isArray(raw.capabilities) ? raw.capabilities : []).map((v) => sanitizeReason(v).slice(0, 64)).filter(Boolean))].slice(0, 24),
    providers: [...new Set((Array.isArray(raw.providers) ? raw.providers : []).map((v) => String(v || '').trim().toLowerCase().slice(0, 128)).filter(Boolean))].slice(0, 96),
    signatures: [...new Set((Array.isArray(raw.signatures) ? raw.signatures : []).map((v) => sanitizeReason(v).slice(0, 160)).filter(Boolean))].slice(0, 96),
    capabilityStrategies: [...new Set((Array.isArray(raw.capabilityStrategies) ? raw.capabilityStrategies : []).map((v) => sanitizeReason(v).toLowerCase().slice(0, 96)).filter(Boolean))].slice(0, 24),
    observedPipelineStages: [...new Set((Array.isArray(raw.observedPipelineStages) ? raw.observedPipelineStages : []).map((v) => sanitizeReason(v).toLowerCase().slice(0, 64)).filter(Boolean))].slice(0, 24),
    sameProviderPositiveProgram: raw.sameProviderPositiveProgram === true,
    positiveProgramFingerprintsByProvider: Object.fromEntries(
      Object.entries(recordValue(raw.positiveProgramFingerprintsByProvider))
        .map(([provider, fingerprint]) => [
          String(provider || '').trim().toLowerCase().slice(0, 128),
          String(fingerprint || '').trim().toLowerCase().slice(0, 256),
        ])
        .filter(([provider, fingerprint]) => provider && /^[0-9a-f:]{64,256}$/.test(fingerprint))
        .slice(0, 96)
    ),
    source: sanitizeReason(raw.source || '').slice(0, 96),
    successCount: nonNegative(raw.successCount),
    failureCount: nonNegative(raw.failureCount),
    validated: true,
    confidence,
    maturity,
    autoApply: maturity === 'trusted' && raw.autoApply === true,
    lastValidatedMode: sanitizeReason(raw.lastValidatedMode || '').slice(0, 32),
  };
}

function mergeLearningQueue(previousQueue, currentQueue) {
  const previousValue = isRecord(previousQueue) ? previousQueue : {};
  const currentValue = isRecord(currentQueue) ? currentQueue : {};
  const sanitizeIds = (rows) => [...new Set(
    (Array.isArray(rows) ? rows : [])
      .map((value) => String(value || '').toLowerCase().slice(0, 128))
      .filter(Boolean)
  )].slice(0, 256);

  const providerState = {};
  const sourceState = isRecord(currentValue.providerState)
    ? currentValue.providerState
    : (isRecord(previousValue.providerState) ? previousValue.providerState : {});
  for (const [provider, raw] of Object.entries(sourceState)) {
    if (!isRecord(raw)) continue;
    const fixtureCursor = isRecord(raw.fixtureCursor) ? Object.fromEntries(
      Object.entries(raw.fixtureCursor)
        .slice(0, 8)
        .map(([key, value]) => [String(key).slice(0, 32), nonNegative(value)])
    ) : {};
    const lastClients = isRecord(raw.lastClients) ? Object.fromEntries(
      Object.entries(raw.lastClients).slice(0, 8).map(([name, row]) => {
        const value = isRecord(row) ? row : {};
        return [String(name).slice(0, 32), {
          verdict: String(value.verdict || '').slice(0, 32),
          runtimeStreams: nonNegative(value.runtimeStreams),
          probedStreams: nonNegative(value.probedStreams),
          playableProbes: nonNegative(value.playableProbes),
          unplayableProbes: nonNegative(value.unplayableProbes),
          inconclusiveProbes: nonNegative(value.inconclusiveProbes),
          identityContradictions: nonNegative(value.identityContradictions),
          identityStatus: String(value.identityStatus || '').slice(0, 32),
          probeCoverageComplete: value.probeCoverageComplete === true,
          hiddenFailure: value.hiddenFailure === true,
        }];
      })
    ) : {};
    providerState[String(provider).toLowerCase().slice(0, 128)] = {
      attemptCount: nonNegative(raw.attemptCount),
      fixtureCursor,
      lastAttemptAt: String(raw.lastAttemptAt || '').slice(0, 64),
      lastStatus: String(raw.lastStatus || '').slice(0, 40),
      lastFixture: String(raw.lastFixture || '').slice(0, 128),
      lastClients,
    };
  }

  const processedThisRun = sanitizeIds(currentValue.processedThisRun);
  const processedSet = new Set(processedThisRun);
  const currentHidden = sanitizeIds(currentValue.hiddenFailureProviders);
  const currentHiddenSet = new Set(currentHidden);
  const retainedPreviousHidden = sanitizeIds(previousValue.hiddenFailureProviders)
    .filter((provider) => !processedSet.has(provider) || currentHiddenSet.has(provider));

  const sanitizeStrictCandidates = (raw) => (Array.isArray(raw) ? raw : [])
    .filter(isRecord)
    .map((r) => {
      const providerId = String(r.providerId || '').trim().toLowerCase();
      const profile = String(r.profile || '').trim().toLowerCase();
      const parent = String(r.parentArtifactSha256 || '').trim().toLowerCase();
      const candidate = String(r.candidateSha256 || '').trim().toLowerCase();
      if (!/^[a-z0-9][a-z0-9_-]{0,127}$/.test(providerId)
          || !/^[a-z][a-z0-9_]{0,95}$/.test(profile)
          || !/^[a-f0-9]{64}$/.test(parent)
          || !/^[a-f0-9]{64}$/.test(candidate)) return null;
      return {
        providerId, profile, parentArtifactSha256: parent,
        candidateSha256: candidate,
        fixtureType: ['movie', 'tv', 'anime'].includes(r.fixtureType) ? r.fixtureType : '',
        strictReplayRequired: true, proofAuthority: false, publicationAllowed: false,
      };
    }).filter(Boolean).slice(0, 96);
  const strictReplayCandidates = sanitizeStrictCandidates(
    currentValue.strictReplayCandidates ?? previousValue.strictReplayCandidates
  );
  return {
    schemaVersion: 2,
    strictReplayCandidates,
    strictReplayProviderCount: strictReplayCandidates.length,
    cycle: nonNegative(currentValue.cycle || previousValue.cycle || 1),
    resumeAcrossDays: true,
    coreEvidenceAuthority: 'hypothesis_only',
    pendingProviders: sanitizeIds(currentValue.pendingProviders ?? previousValue.pendingProviders),
    retryProviders: sanitizeIds(currentValue.retryProviders ?? previousValue.retryProviders),
    completedInCycle: sanitizeIds(currentValue.completedInCycle ?? previousValue.completedInCycle),
    processedThisRun,
    hiddenFailureProviders: sanitizeIds([
      ...retainedPreviousHidden,
      ...currentHidden,
    ]),
    providerState,
    timeBudgetExhausted: currentValue.timeBudgetExhausted === true,
    remainingProviderCount: nonNegative(currentValue.remainingProviderCount),
    retryProviderCount: nonNegative(currentValue.retryProviderCount),
    budgetMinutes: nonNegative(currentValue.budgetMinutes),
    generatedAt: String(currentValue.generatedAt || '').slice(0, 64),
  };
}


function mergeExperimentMemory(previousMemory, runtimeMemory, report, planMap, limit) {
  const map = new Map();
  const previousEntries = Array.isArray(previousMemory?.entries) ? previousMemory.entries : [];
  for (const raw of previousEntries) {
    const row = sanitizeMemoryEntry(raw);
    if (row) map.set(memoryKey(row), row);
  }

  // brain_repair_runtime owns the complete experiment ledger for the sandbox:
  // it records generated failures plus structurally unavailable profiles,
  // candidate-generation failures and non-publishable progress. These events
  // are not all representable in repair-report.rounds, so this read-only
  // runtime memory is the canonical cross-phase source when present.
  const runtimeEntries = Array.isArray(runtimeMemory?.entries) ? runtimeMemory.entries : [];
  for (const raw of runtimeEntries) {
    const row = sanitizeMemoryEntry(raw);
    if (!row) continue;
    const key = memoryKey(row);
    const current = map.get(key);
    if (!current) {
      map.set(key, row);
      continue;
    }
    // Generation-only retries are scheduling evidence, not a new execution.
    // Keep the executed verdict and all of its causal telemetry as one atomic
    // observation. When both sides were executed, an explicitly timestamped
    // newer observation wins; an undated row can never overwrite a dated one.
    const priorExecuted = current.executionObserved === true;
    const incomingExecuted = row.executionObserved === true;
    const priorObserved = observationMillis(current.lastObservedAt);
    const incomingObserved = observationMillis(row.lastObservedAt);
    const retainExecuted = priorExecuted && (
      !incomingExecuted
      || (priorObserved !== null && (incomingObserved === null || incomingObserved < priorObserved))
    );
    const observationSource = retainExecuted ? current : row;
    const merged = {
      ...current,
      ...row,
      attempts: Math.max(nonNegative(current.attempts), nonNegative(row.attempts)),
      successes: Math.max(nonNegative(current.successes), nonNegative(row.successes)),
      failures: Math.max(nonNegative(current.failures), nonNegative(row.failures)),
      consecutiveFailures: Math.max(
        nonNegative(current.consecutiveFailures),
        nonNegative(row.consecutiveFailures),
      ),
      progresses: Math.max(nonNegative(current.progresses), nonNegative(row.progresses)),
      lastSeenAt: row.lastSeenAt || current.lastSeenAt,
      executionObserved: priorExecuted || incomingExecuted,
      generationAttemptObserved: current.generationAttemptObserved === true
        || row.generationAttemptObserved === true,
    };
    for (const field of [
      'lastOutcome', 'lastReason', 'causalExerciseObserved',
      'networkExecutionSummary', 'networkExecutionDelta', 'lastExecutionEvidence',
      'lastObservedAt', 'lastObservedRunId',
    ]) {
      if (Object.prototype.hasOwnProperty.call(observationSource, field)) {
        merged[field] = observationSource[field];
      } else {
        delete merged[field];
      }
    }
    map.set(key, merged);
  }

  // Legacy/fallback path for older sandbox reports that do not expose a
  // runtime experiment ledger. Never double-count the same current attempts
  // when the complete runtime memory is available.
  if (runtimeEntries.length === 0) for (const round of Array.isArray(report.rounds) ? report.rounds : []) {
    const acceptedByRepair = new Map((round?.accepted || []).filter(isRecord).map((row) => [String(row.repair_key || ''), row]));
    const rejectedByRepair = new Map((round?.rejected || []).filter(isRecord).map((row) => [String(row.repair_key || ''), row]));
    for (const attempt of Array.isArray(round?.attempts) ? round.attempts : []) {
      if (!isRecord(attempt) || String(attempt.status || '') !== 'generated') continue;
      const parentKey = String(attempt.parent_key || '');
      const plan = isRecord(planMap[parentKey]) ? planMap[parentKey] : {};
      const providerId = String(plan.providerId || providerFromKey(parentKey)).toLowerCase();
      const profile = String(attempt.profile || '');
      const signature = String(plan.signature || plan.failureClass || 'unknown_failure');
      if (!providerId || !profile || !signature) continue;
      const experimentVariant = nonNegative(plan.experimentVariant);
      const experimentGeneration = Math.max(1, nonNegative(plan.experimentGeneration) || 1);
      const llmAdvisorExperimentFingerprint = String(plan.llmAdvisorExperimentFingerprint || '').trim().toLowerCase().slice(0, 64);
      const key = memoryKey({
        providerId,
        providerVersion: '*',
        parentArtifactSha256: String(plan.parentArtifactSha256 || '').trim().toLowerCase().slice(0, 64),
        parentAuthority: String(plan.parentAuthority || '').trim().toLowerCase().slice(0, 80),
        signature,
        profile,
        positiveProgramFingerprint: String(plan.positiveProgramFingerprint || '').trim().toLowerCase().slice(0, 256),
        strategyImplementationFingerprint: String(plan.strategyImplementationFingerprint || '').trim().toLowerCase().slice(0, 256),
        llmAdvisorExperimentFingerprint,
        experimentVariant,
        experimentGeneration,
      });
      const next = map.get(key) || {
        providerId,
        providerVersion: '*',
        parentArtifactSha256: String(plan.parentArtifactSha256 || '').trim().toLowerCase().slice(0, 64),
        parentAuthority: String(plan.parentAuthority || '').trim().toLowerCase().slice(0, 80),
        signature,
        failureClass: String(plan.failureClass || 'unknown_failure'),
        profile,
        positiveProgramFingerprint: String(plan.positiveProgramFingerprint || '').trim().toLowerCase().slice(0, 256),
        strategyImplementationFingerprint: String(plan.strategyImplementationFingerprint || '').trim().toLowerCase().slice(0, 256),
        llmAdvisorExperimentFingerprint,
        llmAdvisorGuidanceKind: String(plan.llmAdvisorGuidanceKind || '').trim().toLowerCase().slice(0, 64),
        llmAdvisorMetaGapGeneration: Number.isFinite(Number(plan.llmAdvisorMetaGapGeneration))
          ? Math.max(-1, Math.min(100000, Math.trunc(Number(plan.llmAdvisorMetaGapGeneration))))
          : -1,
        experimentVariant,
        experimentGeneration,
        capabilityStrategy: String(plan.capabilityStrategy || '').slice(0, 96),
        observedPipelineStage: String(plan.observedPipelineStage || '').slice(0, 64),
        attempts: 0,
        successes: 0,
        failures: 0,
        consecutiveFailures: 0,
        progresses: 0,
        lastOutcome: null,
        lastReason: null,
        lastSeenAt: null,
      };
      next.experimentVariant = experimentVariant;
      next.experimentGeneration = experimentGeneration;
      if (String(plan.capabilityStrategy || '')) next.capabilityStrategy = String(plan.capabilityStrategy).slice(0, 96);
      if (String(plan.observedPipelineStage || '')) next.observedPipelineStage = String(plan.observedPipelineStage).slice(0, 64);
      if (llmAdvisorExperimentFingerprint) next.llmAdvisorExperimentFingerprint = llmAdvisorExperimentFingerprint;
      if (String(plan.llmAdvisorGuidanceKind || '')) {
        next.llmAdvisorGuidanceKind = String(plan.llmAdvisorGuidanceKind).trim().toLowerCase().slice(0, 64);
      }
      if (plan.llmAdvisorMetaGapGeneration !== undefined && plan.llmAdvisorMetaGapGeneration !== null) {
        const metaGapGeneration = Number(plan.llmAdvisorMetaGapGeneration);
        next.llmAdvisorMetaGapGeneration = Number.isFinite(metaGapGeneration)
          ? Math.max(-1, Math.min(100000, Math.trunc(metaGapGeneration)))
          : -1;
      }
      next.attempts += 1;
      const repairKey = String(attempt.repair_key || '');
      const accepted = acceptedByRepair.get(repairKey);
      const rejected = rejectedByRepair.get(repairKey);
      if (accepted) {
        if (String(accepted.reason || '').startsWith('provisional_quick_')
            || accepted.durable_promotion_eligible === false) {
          next.progresses += 1; next.lastOutcome = 'provisional_quick_candidate_unverified';
          next.lastReason = 'quick_candidate_requires_strict_identity_and_native_replay';
        } else {
          next.successes += 1; next.consecutiveFailures = 0; next.lastOutcome = 'accepted';
          next.lastReason = sanitizeReason(accepted.reason || 'validated_improvement');
        }
      } else if (rejected) {
        next.failures += 1; next.consecutiveFailures += 1; next.lastOutcome = 'rejected';
        next.lastReason = sanitizeReason(rejected.reason || 'no_validated_improvement');
      } else {
        next.lastOutcome = 'generated_without_terminal_outcome';
      }
      next.lastSeenAt = new Date().toISOString();
      map.set(key, next);
    }
  }
  const entries = retainBoundedBrainExperiments(
    [...map.values()].map(sanitizeMemoryEntry).filter(Boolean),
    { limit, minimumPerProvider: 12 },
  );
  return { schemaVersion: 1, updatedAt: new Date().toISOString(), entries };
}
function sanitizeMemoryEntry(raw) {
  if (!isRecord(raw)) return null;
  const providerId = String(raw.providerId || '').trim().toLowerCase().slice(0, 128);
  const signature = String(raw.signature || '').trim().slice(0, 160);
  const profile = String(raw.profile || '').trim().slice(0, 96);
  if (!providerId || !signature || !profile) return null;
  const sourceOutcome = raw.lastOutcome ? String(raw.lastOutcome).slice(0, 48) : null;
  const sourceReason = raw.lastReason ? sanitizeReason(raw.lastReason) : null;
  const provisional = String(sourceReason || '').startsWith('provisional_quick_')
    || sourceOutcome === 'provisional_quick_candidate_unverified';
  const lastOutcome = provisional ? 'provisional_quick_candidate_unverified' : sourceOutcome;
  // A generation failure cannot be promoted into executed negative memory.
  // Normalize legacy rows which incorrectly set executionObserved on
  // not_generated/profile_unavailable outcomes before cross-run persistence.
  const executionObserved = raw.executionObserved === true
    && !['not_generated', 'profile_unavailable'].includes(lastOutcome);
  // Memory created before exact event-plan attribution could persist the next
  // post-g5 strategy as unavailable before it had ever been executed. Drop that
  // stale debt at persistence time as well as planner-read time so it cannot
  // pollute avoid_failed_profile proposals or accumulate indefinitely.
  if (
    POST_EXHAUSTION_STRATEGY_PROFILES.has(profile)
    && lastOutcome === 'profile_unavailable'
    && executionObserved !== true
  ) return null;
  const llmAdvisorExperimentFingerprintRaw = String(raw.llmAdvisorExperimentFingerprint || '').trim().toLowerCase();
  const llmAdvisorExperimentFingerprint = /^[0-9a-f]{64}$/.test(llmAdvisorExperimentFingerprintRaw)
    ? llmAdvisorExperimentFingerprintRaw
    : '';
  const llmAdvisorGuidanceKind = String(raw.llmAdvisorGuidanceKind || '')
    .trim().toLowerCase().replace(/[^a-z0-9._-]+/g, '').slice(0, 64);
  const llmAdvisorMetaGapGenerationRaw = Number(raw.llmAdvisorMetaGapGeneration);
  const llmAdvisorMetaGapGeneration = Number.isFinite(llmAdvisorMetaGapGenerationRaw)
    ? Math.max(-1, Math.min(100000, Math.trunc(llmAdvisorMetaGapGenerationRaw)))
    : -1;
  const networkExecutionSummary = sanitizeNetworkExecutionSummary(raw.networkExecutionSummary);
  const networkExecutionDelta = sanitizeNetworkExecutionDelta(raw.networkExecutionDelta);
  const lastExecutionEvidence = sanitizeLastExecutionEvidence(raw.lastExecutionEvidence);
  const parentArtifactSha256Raw = String(raw.parentArtifactSha256 || '').trim().toLowerCase();
  const parentArtifactSha256 = /^[0-9a-f]{64}$/.test(parentArtifactSha256Raw)
    ? parentArtifactSha256Raw
    : '';
  const parentAuthority = String(raw.parentAuthority || '')
    .trim().toLowerCase().replace(/[^a-z0-9._-]+/g, '').slice(0, 80);
  const lastObservedAt = executionObserved ? sanitizeObservedAt(raw.lastObservedAt) : '';
  const lastObservedRunId = executionObserved ? sanitizeObservedRunId(raw.lastObservedRunId) : 0;
  return {
    providerId,
    providerVersion: String(raw.providerVersion || '*').trim().slice(0, 64) || '*',
    parentArtifactSha256,
    parentAuthority,
    signature,
    failureClass: String(raw.failureClass || 'unknown_failure').trim().slice(0, 96),
    profile,
    positiveProgramFingerprint: String(raw.positiveProgramFingerprint || '').trim().toLowerCase().slice(0, 256),
    strategyImplementationFingerprint: String(raw.strategyImplementationFingerprint || '').trim().toLowerCase().slice(0, 256),
    llmAdvisorExperimentFingerprint,
    llmAdvisorGuidanceKind,
    llmAdvisorMetaGapGeneration,
    experimentVariant: nonNegative(raw.experimentVariant),
    experimentGeneration: Math.max(1, nonNegative(raw.experimentGeneration) || 1),
    capabilityStrategy: String(raw.capabilityStrategy || '').trim().toLowerCase().slice(0, 96),
    observedPipelineStage: String(raw.observedPipelineStage || '').trim().toLowerCase().slice(0, 64),
    attempts: nonNegative(raw.attempts),
    successes: provisional ? 0 : nonNegative(raw.successes),
    failures: nonNegative(raw.failures),
    consecutiveFailures: nonNegative(raw.consecutiveFailures),
    progresses: provisional ? Math.max(1, nonNegative(raw.progresses)) : nonNegative(raw.progresses),
    lastOutcome,
    lastReason: provisional ? 'quick_candidate_requires_strict_identity_and_native_replay' : sourceReason,
    lastSeenAt: raw.lastSeenAt ? String(raw.lastSeenAt).slice(0, 48) : null,
    ...(lastObservedAt ? { lastObservedAt } : {}),
    ...(lastObservedRunId ? { lastObservedRunId } : {}),
    executionObserved,
    ...(typeof raw.causalExerciseObserved === 'boolean'
      ? { causalExerciseObserved: raw.causalExerciseObserved }
      : {}),
    generationAttemptObserved: lastOutcome === 'not_generated' || raw.generationAttemptObserved === true,
    ...(networkExecutionSummary ? { networkExecutionSummary } : {}),
    ...(networkExecutionDelta ? { networkExecutionDelta } : {}),
    ...(lastExecutionEvidence ? { lastExecutionEvidence } : {}),
  };
}
function memoryKey(row) {
  return [
    row.providerId,
    row.providerVersion || '*',
    row.parentArtifactSha256 || '',
    row.parentAuthority || '',
    row.signature,
    row.profile,
    row.positiveProgramFingerprint || '',
    row.strategyImplementationFingerprint || '',
    row.llmAdvisorExperimentFingerprint || '',
    `g${Math.max(1, nonNegative(row.experimentGeneration) || 1)}`,
    `v${nonNegative(row.experimentVariant)}`,
  ].join('::');
}
function providerFromKey(value) { const raw = String(value || '').split('::', 1)[0]; const parts = raw.split(':'); return parts.length > 1 ? parts.slice(1).join(':') : raw; }
function sanitizeLastExecutionEvidence(raw) {
  if (!isRecord(raw)) return null;
  const bounded = (value) => Math.min(10000, nonNegative(value));
  return {
    streamsReturnedBefore: bounded(raw.streamsReturnedBefore),
    streamsReturnedAfter: bounded(raw.streamsReturnedAfter),
    streamsPlayableBefore: bounded(raw.streamsPlayableBefore),
    streamsPlayableAfter: bounded(raw.streamsPlayableAfter),
    identityContradictionsBefore: bounded(raw.identityContradictionsBefore),
    identityContradictionsAfter: bounded(raw.identityContradictionsAfter),
    explorationReason: sanitizeReason(raw.explorationReason || '').slice(0, 120),
    proofAuthority: false,
    publicationAuthority: false,
    rawAddressRetained: false,
    headersRetained: false,
    bodyRetained: false,
  };
}

function sanitizePlayerResponseFields(raw) {
  if (!Array.isArray(raw)) return [];
  const pattern = /^[A-Za-z_$][\w$-]{0,47}(?:\[\])?(?:\.[A-Za-z_$][\w$-]{0,47}(?:\[\])?){0,5}:(?:string|number|boolean|object|array|null)$/;
  const sensitive = /key|token|auth|signature|secret|password|cookie|session|nonce/i;
  return [...new Set(raw.slice(0, 256)
    .map((value) => String(value || '').trim())
    .filter((value) => value.length <= 192 && pattern.test(value) && !sensitive.test(value.split(':', 1)[0])))].sort().slice(0, 64);
}

function sanitizeObservedAt(raw) {
  const value = String(raw || '').trim();
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})$/.test(value)) return '';
  return Number.isFinite(Date.parse(value)) ? value.slice(0, 48) : '';
}
function observationMillis(raw) {
  const value = sanitizeObservedAt(raw);
  if (!value) return null;
  const stamp = Date.parse(value);
  return Number.isFinite(stamp) ? stamp : null;
}
function sanitizeObservedRunId(raw) {
  const value = Number(raw);
  return Number.isSafeInteger(value) && value > 0 && value <= 999999999999 ? value : 0;
}
function sanitizeEnumList(raw, allowed, limit = 16) {
  if (!Array.isArray(raw)) return [];
  return [...new Set(raw.slice(0, 256)
    .map((value) => String(value || '').trim().toLowerCase())
    .filter((value) => allowed.has(value)))].sort().slice(0, limit);
}

function sanitizeNetworkExecutionSummary(raw) {
  if (!isRecord(raw)) return null;
  const bucketNames = ['2xx', '3xx', '4xx', '5xx', 'network'];
  const rawBuckets = isRecord(raw.statusBuckets) ? raw.statusBuckets : {};
  const statusBuckets = Object.fromEntries(bucketNames.map((name) => [name, Math.min(10000, nonNegative(rawBuckets[name]))]));
  const methods = [...new Set((Array.isArray(raw.methods) ? raw.methods : [])
    .map((value) => String(value || '').toUpperCase())
    .filter((value) => ['GET', 'POST', 'HEAD'].includes(value)))].sort();
  const allowedStages = new Set(['search', 'content_lookup', 'detail', 'episode', 'player', 'media', 'provider_fetch', 'other']);
  const stages = [...new Set((Array.isArray(raw.stages) ? raw.stages : [])
    .map((value) => String(value || '').trim().toLowerCase())
    .filter((value) => allowedStages.has(value)))].sort();
  const allowedKinds = new Set(['html', 'json', 'javascript', 'text', 'binary', 'media']);
  const responseKinds = [...new Set((Array.isArray(raw.responseKinds) ? raw.responseKinds : [])
    .map((value) => String(value || '').trim().toLowerCase())
    .filter((value) => allowedKinds.has(value)))].sort();
  let deepestStage = String(raw.deepestStage || 'none').trim().toLowerCase();
  if (!allowedStages.has(deepestStage) && deepestStage !== 'none') deepestStage = 'none';
  return {
    schemaVersion: 1,
    providerRequestCount: Math.min(10000, nonNegative(raw.providerRequestCount)),
    successfulProviderRequestCount: Math.min(10000, nonNegative(raw.successfulProviderRequestCount)),
    networkFailureCount: Math.min(10000, nonNegative(raw.networkFailureCount)),
    statusBuckets,
    methods,
    stages,
    deepestStage,
    responseKinds,
    playerResponseFields: sanitizePlayerResponseFields(raw.playerResponseFields),
    ...(Object.prototype.hasOwnProperty.call(raw, 'successfulPlayerResponseCount')
      ? { successfulPlayerResponseCount: Math.min(256, nonNegative(raw.successfulPlayerResponseCount)) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'playerResponseKinds')
      ? { playerResponseKinds: sanitizeEnumList(raw.playerResponseKinds, new Set(['html', 'json', 'javascript', 'text', 'binary', 'media']), 8) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'playerScriptResourceCount')
      ? { playerScriptResourceCount: Math.min(256, nonNegative(raw.playerScriptResourceCount)) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'playerInlineFieldCount')
      ? { playerInlineFieldCount: Math.min(256, nonNegative(raw.playerInlineFieldCount)) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'playerContinuationRequestCount')
      ? { playerContinuationRequestCount: Math.min(256, nonNegative(raw.playerContinuationRequestCount)) }
      : {}),
    ...Object.fromEntries([
      'playerContinuationInvocationCount',
      'playerContinuationDocumentCount',
      'playerContinuationRowExtractedCount',
      'playerContinuationOriginRejectedCount',
      'playerContinuationFingerprintDuplicateCount',
      'playerContinuationUrlDuplicateCount',
      'playerContinuationRowExecutedCount',
      'playerContinuationExternalScriptCount',
      'playerContinuationExternalFetchAcceptedCount',
      'playerContinuationExternalLengthRejectedCount',
      'playerContinuationExternalTypeRejectedCount',
      'playerContinuationExternalHtmlRejectedCount',
      'playerContinuationExternalCodeAcceptedCount',
      'playerContinuationExternalRowExtractedCount',
      'playerContinuationExternalOriginRejectedCount',
      'playerContinuationExternalRowExecutedCount',
      'playerContinuationExternalDocumentProducedCount',
      'playerContinuationExternalRowResponse2xxCount',
      'playerContinuationExternalRowResponse3xxCount',
      'playerContinuationExternalRowResponse4xxCount',
      'playerContinuationExternalRowResponse401Count',
      'playerContinuationExternalRowResponse403Count',
      'playerContinuationExternalRowResponse404Count',
      'playerContinuationExternalRow404PathPlayerRootBareCount',
      'playerContinuationExternalRow404PathPlayerRootSingleNumericCount',
      'playerContinuationExternalRow404PathPlayerRootSingleIdlikeCount',
      'playerContinuationExternalRow404PathPlayerRootSingleSlugCount',
      'playerContinuationExternalRow404PathPlayerRootMultiCount',
      'playerContinuationExternalRow404PathPlayerNestedCount',
      'playerContinuationExternalRow404PathOtherCount',
      'playerContinuationExternalRow404QueryPresentCount',
      'playerContinuationExternalRow404QueryAbsentCount',
      'playerContinuationExternalRowResponse405Count',
      'playerContinuationExternalRowResponse409Count',
      'playerContinuationExternalRowResponse422Count',
      'playerContinuationExternalRowResponse429Count',
      'playerContinuationExternalRowResponse4xxOtherCount',
      'playerContinuationExternalRowMethodGetCount',
      'playerContinuationExternalRowMethodPostCount',
      'playerContinuationExternalRowBodyNoneCount',
      'playerContinuationExternalRowBodyJsonCount',
      'playerContinuationExternalRowBodyFormCount',
      'playerContinuationExternalRowBodyRawCount',
      'playerContinuationExternalRowBodyOtherCount',
      'playerContinuationExternalRowCookiePresentCount',
      'playerContinuationExternalRowCookieAbsentCount',
      'playerContinuationExternalRowResponse5xxCount',
      'playerContinuationExternalRowResponseOtherCount',
      'playerContinuationExternalRowNetworkErrorCount',
      'playerContinuationExternalRowRedirectSameOriginCount',
      'playerContinuationExternalRowRedirectCrossOriginCount',
      'playerContinuationExternalRowRedirectInvalidCount',
      'playerContinuationExternalCallCount',
      'playerContinuationExternalFetchCallCount',
      'playerContinuationExternalMemberCallCount',
      'playerContinuationExternalAjaxCallCount',
      'playerContinuationExternalXhrCallCount',
      'playerContinuationExternalStaticUrlRejectedCount',
      'playerContinuationExternalBodyRejectedCount',
      'playerContinuationExternalIntentRejectedCount',
      'playerContinuationExternalIntentSensitiveRejectedCount',
      'playerContinuationExternalIntentPlayerPathRejectedCount',
      'playerContinuationExternalIntentOtherRejectedCount',
      'playerContinuationExternalStaticCandidateAcceptedCount',
      'playerContinuationExternalDirectLiteralMemberResolvedCount',
      'playerContinuationExternalUrlValueUnresolvedCount',
      'playerContinuationExternalUrlAddressRejectedCount',
      'playerContinuationExternalUrlOriginRejectedCount',
      'playerContinuationExternalUrlShapeIdentifierCount',
      'playerContinuationExternalUrlShapeMemberCount',
      'playerContinuationExternalUrlShapeTemplateCount',
      'playerContinuationExternalUrlShapeConcatCount',
      'playerContinuationExternalUrlShapeCallCount',
      'playerContinuationExternalUrlShapeConditionalCount',
      'playerContinuationExternalUrlShapeOtherCount',
      'playerContinuationExternalUrlIdentifierCollectedUnresolvedCount',
      'playerContinuationExternalUrlIdentifierDeclarationUncollectedCount',
      'playerContinuationExternalUrlIdentifierNoDeclarationCount',
      'playerContinuationExternalUrlIdentifierRhsIdentifierCount',
      'playerContinuationExternalUrlIdentifierRhsMemberCount',
      'playerContinuationExternalUrlIdentifierRhsTemplateCount',
      'playerContinuationExternalUrlIdentifierRhsConcatCount',
      'playerContinuationExternalUrlIdentifierRhsCallCount',
      'playerContinuationExternalUrlIdentifierRhsConditionalCount',
      'playerContinuationExternalUrlIdentifierRhsOtherCount',
    ].filter((key) => Object.prototype.hasOwnProperty.call(raw, key))
      .map((key) => [key, Math.min(256, nonNegative(raw[key]))])),
    ...(Object.prototype.hasOwnProperty.call(raw, 'playerContinuationStatusBuckets')
      ? { playerContinuationStatusBuckets: Object.fromEntries(
        ['2xx', '3xx', '4xx', '5xx', 'network'].map((name) => [
          name, Math.min(256, nonNegative(isRecord(raw.playerContinuationStatusBuckets) ? raw.playerContinuationStatusBuckets[name] : 0)),
        ]),
      ) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'playerContinuationResponseKinds')
      ? { playerContinuationResponseKinds: sanitizeEnumList(raw.playerContinuationResponseKinds, new Set(['html', 'json', 'javascript', 'text', 'binary', 'media']), 8) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'externalScriptBootstrapRequestCount')
      ? { externalScriptBootstrapRequestCount: Math.min(256, nonNegative(raw.externalScriptBootstrapRequestCount)) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'externalScriptBootstrapStatusBuckets')
      ? { externalScriptBootstrapStatusBuckets: Object.fromEntries(
        ['2xx', '3xx', '4xx', '5xx', 'network'].map((name) => [
          name, Math.min(256, nonNegative(isRecord(raw.externalScriptBootstrapStatusBuckets) ? raw.externalScriptBootstrapStatusBuckets[name] : 0)),
        ]),
      ) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'externalScriptBootstrapResponseKinds')
      ? { externalScriptBootstrapResponseKinds: sanitizeEnumList(raw.externalScriptBootstrapResponseKinds, new Set(['html', 'json', 'javascript', 'text', 'binary', 'media']), 8) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'playerScriptResourceKinds')
      ? { playerScriptResourceKinds: sanitizeEnumList(raw.playerScriptResourceKinds, new Set(['absolute_url', 'protocol_relative_url', 'root_relative_url', 'relative_path']), 8) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'playerScriptResourceRoles')
      ? { playerScriptResourceRoles: sanitizeEnumList(raw.playerScriptResourceRoles, new Set(['app_entry', 'start_entry', 'chunk', 'other_script']), 8) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'playerScriptResourceLocations')
      ? { playerScriptResourceLocations: sanitizeEnumList(raw.playerScriptResourceLocations, new Set(['src_attribute', 'inline_import']), 8) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'playerScriptResourceOrigins')
      ? { playerScriptResourceOrigins: sanitizeEnumList(raw.playerScriptResourceOrigins, new Set(['same_origin', 'cross_origin', 'unknown']), 8) }
      : {}),
    proofAuthority: false,
    publicationAuthority: false,
    rawAddressRetained: false,
    headersRetained: false,
    bodyRetained: false,
  };
}
function sanitizeNetworkExecutionDelta(raw) {
  if (!isRecord(raw)) return null;
  const signed = (value, limit = 10000) => {
    const number = exactIntegerTelemetry(value);
    return number === null ? 0 : Math.max(-limit, Math.min(limit, number));
  };
  const bucketNames = ['2xx', '3xx', '4xx', '5xx', 'network'];
  const rawBuckets = isRecord(raw.statusBucketDelta) ? raw.statusBucketDelta : {};
  const statusBucketDelta = Object.fromEntries(
    bucketNames.map((name) => [name, signed(rawBuckets[name])]),
  );
  const methods = [...new Set((Array.isArray(raw.newMethods) ? raw.newMethods : [])
    .map((value) => String(value || '').toUpperCase())
    .filter((value) => ['GET', 'POST', 'HEAD'].includes(value)))].sort();
  const allowedStages = new Set(['search', 'content_lookup', 'detail', 'episode', 'player', 'media', 'provider_fetch', 'other']);
  const newStages = [...new Set((Array.isArray(raw.newStages) ? raw.newStages : [])
    .map((value) => String(value || '').trim().toLowerCase())
    .filter((value) => allowedStages.has(value)))].sort();
  const allowedKinds = new Set(['html', 'json', 'javascript', 'text', 'binary', 'media']);
  const newResponseKinds = [...new Set((Array.isArray(raw.newResponseKinds) ? raw.newResponseKinds : [])
    .map((value) => String(value || '').trim().toLowerCase())
    .filter((value) => allowedKinds.has(value)))].sort();
  let parentDeepestStage = String(raw.parentDeepestStage || 'none').trim().toLowerCase();
  let candidateDeepestStage = String(raw.candidateDeepestStage || 'none').trim().toLowerCase();
  if (!allowedStages.has(parentDeepestStage) && parentDeepestStage !== 'none') parentDeepestStage = 'none';
  if (!allowedStages.has(candidateDeepestStage) && candidateDeepestStage !== 'none') candidateDeepestStage = 'none';
  return {
    schemaVersion: 1,
    providerRequestDelta: signed(raw.providerRequestDelta),
    successfulProviderRequestDelta: signed(raw.successfulProviderRequestDelta),
    networkFailureDelta: signed(raw.networkFailureDelta),
    statusBucketDelta,
    newMethods: methods,
    newStages,
    newResponseKinds,
    newPlayerResponseFields: sanitizePlayerResponseFields(raw.newPlayerResponseFields),
    ...(Object.prototype.hasOwnProperty.call(raw, 'successfulPlayerResponseDelta')
      ? { successfulPlayerResponseDelta: signed(raw.successfulPlayerResponseDelta, 256) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'newPlayerResponseKinds')
      ? { newPlayerResponseKinds: sanitizeEnumList(raw.newPlayerResponseKinds, new Set(['html', 'json', 'javascript', 'text', 'binary', 'media']), 8) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'playerScriptResourceDelta')
      ? { playerScriptResourceDelta: signed(raw.playerScriptResourceDelta, 256) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'playerInlineFieldDelta')
      ? { playerInlineFieldDelta: signed(raw.playerInlineFieldDelta, 256) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'playerContinuationRequestDelta')
      ? { playerContinuationRequestDelta: signed(raw.playerContinuationRequestDelta, 256) }
      : {}),
    ...Object.fromEntries([
      'playerContinuationInvocationDelta',
      'playerContinuationDocumentDelta',
      'playerContinuationRowExtractedDelta',
      'playerContinuationOriginRejectedDelta',
      'playerContinuationFingerprintDuplicateDelta',
      'playerContinuationUrlDuplicateDelta',
      'playerContinuationRowExecutedDelta',
      'playerContinuationExternalScriptDelta',
      'playerContinuationExternalFetchAcceptedDelta',
      'playerContinuationExternalLengthRejectedDelta',
      'playerContinuationExternalTypeRejectedDelta',
      'playerContinuationExternalHtmlRejectedDelta',
      'playerContinuationExternalCodeAcceptedDelta',
      'playerContinuationExternalRowExtractedDelta',
      'playerContinuationExternalOriginRejectedDelta',
      'playerContinuationExternalRowExecutedDelta',
      'playerContinuationExternalDocumentProducedDelta',
      'playerContinuationExternalRowResponse2xxDelta',
      'playerContinuationExternalRowResponse3xxDelta',
      'playerContinuationExternalRowResponse4xxDelta',
      'playerContinuationExternalRowResponse401Delta',
      'playerContinuationExternalRowResponse403Delta',
      'playerContinuationExternalRowResponse404Delta',
      'playerContinuationExternalRow404PathPlayerRootBareDelta',
      'playerContinuationExternalRow404PathPlayerRootSingleNumericDelta',
      'playerContinuationExternalRow404PathPlayerRootSingleIdlikeDelta',
      'playerContinuationExternalRow404PathPlayerRootSingleSlugDelta',
      'playerContinuationExternalRow404PathPlayerRootMultiDelta',
      'playerContinuationExternalRow404PathPlayerNestedDelta',
      'playerContinuationExternalRow404PathOtherDelta',
      'playerContinuationExternalRow404QueryPresentDelta',
      'playerContinuationExternalRow404QueryAbsentDelta',
      'playerContinuationExternalRowResponse405Delta',
      'playerContinuationExternalRowResponse409Delta',
      'playerContinuationExternalRowResponse422Delta',
      'playerContinuationExternalRowResponse429Delta',
      'playerContinuationExternalRowResponse4xxOtherDelta',
      'playerContinuationExternalRowMethodGetDelta',
      'playerContinuationExternalRowMethodPostDelta',
      'playerContinuationExternalRowBodyNoneDelta',
      'playerContinuationExternalRowBodyJsonDelta',
      'playerContinuationExternalRowBodyFormDelta',
      'playerContinuationExternalRowBodyRawDelta',
      'playerContinuationExternalRowBodyOtherDelta',
      'playerContinuationExternalRowCookiePresentDelta',
      'playerContinuationExternalRowCookieAbsentDelta',
      'playerContinuationExternalRowResponse5xxDelta',
      'playerContinuationExternalRowResponseOtherDelta',
      'playerContinuationExternalRowNetworkErrorDelta',
      'playerContinuationExternalRowRedirectSameOriginDelta',
      'playerContinuationExternalRowRedirectCrossOriginDelta',
      'playerContinuationExternalRowRedirectInvalidDelta',
      'playerContinuationExternalCallDelta',
      'playerContinuationExternalFetchCallDelta',
      'playerContinuationExternalMemberCallDelta',
      'playerContinuationExternalAjaxCallDelta',
      'playerContinuationExternalXhrCallDelta',
      'playerContinuationExternalStaticUrlRejectedDelta',
      'playerContinuationExternalBodyRejectedDelta',
      'playerContinuationExternalIntentRejectedDelta',
      'playerContinuationExternalIntentSensitiveRejectedDelta',
      'playerContinuationExternalIntentPlayerPathRejectedDelta',
      'playerContinuationExternalIntentOtherRejectedDelta',
      'playerContinuationExternalStaticCandidateAcceptedDelta',
      'playerContinuationExternalDirectLiteralMemberResolvedDelta',
      'playerContinuationExternalUrlValueUnresolvedDelta',
      'playerContinuationExternalUrlAddressRejectedDelta',
      'playerContinuationExternalUrlOriginRejectedDelta',
      'playerContinuationExternalUrlShapeIdentifierDelta',
      'playerContinuationExternalUrlShapeMemberDelta',
      'playerContinuationExternalUrlShapeTemplateDelta',
      'playerContinuationExternalUrlShapeConcatDelta',
      'playerContinuationExternalUrlShapeCallDelta',
      'playerContinuationExternalUrlShapeConditionalDelta',
      'playerContinuationExternalUrlShapeOtherDelta',
      'playerContinuationExternalUrlIdentifierCollectedUnresolvedDelta',
      'playerContinuationExternalUrlIdentifierDeclarationUncollectedDelta',
      'playerContinuationExternalUrlIdentifierNoDeclarationDelta',
      'playerContinuationExternalUrlIdentifierRhsIdentifierDelta',
      'playerContinuationExternalUrlIdentifierRhsMemberDelta',
      'playerContinuationExternalUrlIdentifierRhsTemplateDelta',
      'playerContinuationExternalUrlIdentifierRhsConcatDelta',
      'playerContinuationExternalUrlIdentifierRhsCallDelta',
      'playerContinuationExternalUrlIdentifierRhsConditionalDelta',
      'playerContinuationExternalUrlIdentifierRhsOtherDelta',
    ].filter((key) => Object.prototype.hasOwnProperty.call(raw, key))
      .map((key) => [key, signed(raw[key], 256)])),
    ...(Object.prototype.hasOwnProperty.call(raw, 'playerContinuationStatusBucketDelta')
      ? { playerContinuationStatusBucketDelta: Object.fromEntries(
        ['2xx', '3xx', '4xx', '5xx', 'network'].map((name) => [
          name, signed(isRecord(raw.playerContinuationStatusBucketDelta) ? raw.playerContinuationStatusBucketDelta[name] : 0, 256),
        ]),
      ) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'newPlayerContinuationResponseKinds')
      ? { newPlayerContinuationResponseKinds: sanitizeEnumList(raw.newPlayerContinuationResponseKinds, new Set(['html', 'json', 'javascript', 'text', 'binary', 'media']), 8) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'externalScriptBootstrapRequestDelta')
      ? { externalScriptBootstrapRequestDelta: signed(raw.externalScriptBootstrapRequestDelta, 256) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'externalScriptBootstrapStatusBucketDelta')
      ? { externalScriptBootstrapStatusBucketDelta: Object.fromEntries(
        ['2xx', '3xx', '4xx', '5xx', 'network'].map((name) => [
          name, signed(isRecord(raw.externalScriptBootstrapStatusBucketDelta) ? raw.externalScriptBootstrapStatusBucketDelta[name] : 0, 256),
        ]),
      ) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'newExternalScriptBootstrapResponseKinds')
      ? { newExternalScriptBootstrapResponseKinds: sanitizeEnumList(raw.newExternalScriptBootstrapResponseKinds, new Set(['html', 'json', 'javascript', 'text', 'binary', 'media']), 8) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'newPlayerScriptResourceKinds')
      ? { newPlayerScriptResourceKinds: sanitizeEnumList(raw.newPlayerScriptResourceKinds, new Set(['absolute_url', 'protocol_relative_url', 'root_relative_url', 'relative_path']), 8) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'newPlayerScriptResourceRoles')
      ? { newPlayerScriptResourceRoles: sanitizeEnumList(raw.newPlayerScriptResourceRoles, new Set(['app_entry', 'start_entry', 'chunk', 'other_script']), 8) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'newPlayerScriptResourceLocations')
      ? { newPlayerScriptResourceLocations: sanitizeEnumList(raw.newPlayerScriptResourceLocations, new Set(['src_attribute', 'inline_import']), 8) }
      : {}),
    ...(Object.prototype.hasOwnProperty.call(raw, 'newPlayerScriptResourceOrigins')
      ? { newPlayerScriptResourceOrigins: sanitizeEnumList(raw.newPlayerScriptResourceOrigins, new Set(['same_origin', 'cross_origin', 'unknown']), 8) }
      : {}),
    parentDeepestStage,
    candidateDeepestStage,
    stageRankDelta: Object.prototype.hasOwnProperty.call(raw, 'stageRankDelta')
      && (raw.stageRankDelta === null || exactIntegerTelemetry(raw.stageRankDelta) === null)
      ? null
      : signed(raw.stageRankDelta, 16),
    stageAdvanced: raw.stageAdvanced === true,
    proofAuthority: false,
    publicationAuthority: false,
    rawAddressRetained: false,
    headersRetained: false,
    bodyRetained: false,
  };
}

function sanitizeReason(value) { return String(value || '').replace(/https?:\/\/\S+/gi, '<url>').replace(/(?:(?:token|authorization|cookie|secret)\s*[:=]\s*)\S+/gi, 'credential=<redacted>').replace(/\s+/g, ' ').trim().slice(0, 240); }
function exactIntegerTelemetry(value) {
  if (value === undefined || value === null) return 0;
  if (typeof value === 'number') return Number.isSafeInteger(value) ? value : null;
  if (typeof value !== 'string') return null;
  const token = value.trim();
  if (!/^[+-]?[0-9]+$/.test(token)) return null;
  const number = Number(token);
  return Number.isSafeInteger(number) ? number : null;
}
function nonNegative(value) {
  const number = exactIntegerTelemetry(value);
  return number === null ? 0 : Math.max(0, number);
}
function priorityScore(value) { return ({ critical: 4, high: 3, medium: 2, low: 1 })[String(value)] || 0; }
function dedupeProposals(rows) {
  const seen = new Set(); const out = [];
  for (const row of rows) {
    const key = [row.type, row.providerId || '', row.failureClass || '', row.profile || '', row.historicalDelta || '', row.target || ''].join('::');
    if (seen.has(key)) continue;
    seen.add(key); out.push(row);
  }
  return out.slice(0, 300);
}
function renderMarkdown(data) {
  const lines = [
    `# ${data.brain?.name ?? 'NiakVIO Brain'} — Learning Lab`, '',
    'Daily sandbox execution and sanitized cross-day memory. Nothing in this report publishes a provider or manifest to production automatically.', '',
    `Generated: ${data.generatedAt}`, '',
    `Learned skills observed: **${data.learnedSkillCount}**`,
    `Negative-memory entries: **${data.experimentMemory.entries.length}**`,
    `Historical high/critical unresolved: **${Number(data.historicalTraining.stats?.unresolvedHighPriority || 0)}**`,
    `Native repair-priority providers: **${data.nativeFeedback.repairPriorityProviders.length}**`,
    `Native reader failures: **${data.nativeFeedback.nativeReaderFailures}**`,
    `Targeted learning Lab: **${data.nativeFeedback.targetedLab?.status || 'none'}**${data.nativeFeedback.targetedLab?.providerId ? ` — ${data.nativeFeedback.targetedLab.providerId} / ${data.nativeFeedback.targetedLab.fixtureSlug}` : ''}`, '',
    '## Highest-priority proposals', '',
  ];
  const ordered = [...data.proposals].sort((a, b) => priorityScore(b.priority) - priorityScore(a.priority));
  if (!ordered.length) lines.push('No new proposal this run.');
  ordered.slice(0, 100).forEach((proposal, index) => {
    lines.push(`### ${index + 1}. ${proposal.type} — ${proposal.priority || 'low'}`, '');
    if (proposal.providerId) lines.push(`Provider: \`${proposal.providerId}\``);
    if (proposal.failureClass) lines.push(`Failure class: \`${proposal.failureClass}\``);
    if (proposal.profile) lines.push(`Profile: \`${proposal.profile}\``);
    lines.push(proposal.reason || '');
    if (proposal.proposal) lines.push('', proposal.proposal);
    if (proposal.proposedSkill) lines.push('', `Candidate composition: \`${proposal.proposedSkill.compose.join(' → ')}\``);
    lines.push('');
  });
  lines.push('## Privacy', '', data.privacy, '');
  return lines.join('\n');
}
function recordValue(value) { return isRecord(value) ? value : {}; }
function isRecord(value) { return Boolean(value) && typeof value === 'object' && !Array.isArray(value); }
function arg(name) { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : null; }
function optionalArg(name) { const value = arg(name); return value ? path.resolve(value) : null; }
function resolveArg(name, fallback) { return path.resolve(arg(name) || fallback); }
function readJson(file, fallback) { try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch { return fallback; } }
