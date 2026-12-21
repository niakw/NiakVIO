#!/usr/bin/env node
import fs from "node:fs";
import crypto from "node:crypto";
import process from "node:process";
import { BRAIN_CONTROL_PLANE_VERSION, classifyFailure, planRepair } from "../src/repair-brain.mjs";
import { evidenceSignature } from "../src/recipe-memory.mjs";
import { profileGeneratorFingerprintMaterial, profileRuntimeFingerprintMaterial } from "../src/strategy-fingerprint.mjs";

let input;
let rawInput = "";
try {
  const inputFile = String(process.env.NUVIO_BRAIN_PLANNER_INPUT_FILE || "").trim();
  rawInput = inputFile ? fs.readFileSync(inputFile, "utf8") : fs.readFileSync(0, "utf8");
  input = JSON.parse(rawInput || "{}");
} catch (error) {
  const reason = String(error?.name || "Error").replace(/[^A-Za-z0-9_.-]/g, "").slice(0, 48);
  process.stderr.write(`brain_planner_input_invalid bytes=${Buffer.byteLength(rawInput || "", "utf8")} reason=${reason}\n`);
  process.exit(2);
}

const policy = asRecord(input.policy);
const production = asRecord(policy.production);
const maturity = asRecord(policy.skillMaturity);
const globalSkillConfig = readJsonFile("engine_v2/config/global-repair-skills.json", {});
const coreRepairConfig = readJsonFile("engine_v2/config/core-repair-types.json", {});
const providerOverrides = readJsonFile("provider-overrides.json", {});
const learningMode = stringValue(input.mode, "quick") === "learning";
const explorationMode = learningMode || input.explorationChain === true;
const skillTransfer = asRecord(production.learnedSkillTransferPolicy);
const learnedSkillInputAllowed = learningMode || production.learnedSkillInputAllowed === true;
const negativeMemoryPolicy = asRecord(production.negativeExperimentMemory);
const attemptMemory = asArray(input.negativeMemory).filter(isRecord);
const negativeMemory = attemptMemory
  // Executable bytes can run without exercising the causal mechanism. Such
  // rows remain diagnostic history but cannot veto a strategy as a negative.
  // Legacy rows omit the field and remain fail-closed.
  .filter((row) => row.causalExerciseObserved !== false);
const historicalSolutions = asArray(input.historicalSolutions).filter(isRecord);
const llmGuidance = asArray(input.llmGuidance).filter(isRecord);
const inputLearnedSkills = normalizeLearnedSkills(input.learnedSkills);
const learnedSkills = [
  ...(
    learnedSkillInputAllowed
      ? inputLearnedSkills
      : inputLearnedSkills.filter((skill) => (
          skill.validated === true
          && skill.sameProviderPositiveProgram === true
        ))
  ),
  ...(learningMode ? normalizeLearnedSkills(asRecord(globalSkillConfig).skills) : []),
];
const runtimeCompatibility = buildRuntimeCompatibility(
  readJsonFile("automation/nuvio-client-compatibility-matrix.json", {}),
);
const HISTORICAL_SOLUTION_PROFILES = {
  provider_owned_origin_header_and_domain_replay: "provider_origin_failover_v1",
  search_detail_player_terminal_traversal: "proven_route_terminal_traversal_v1",
  terminal_media_extractor_with_playback_validation: "chain_terminal_extractor_v1",
  same_provider_candidate_program_replay: "retained_candidate_replay_v1",
  proven_request_program_and_terminal_extraction: "player_media_extractor_v1",
  discover_api_from_current_page_and_bundles: "transport_request_differential_v1",
  provider_owned_api_request_differential: "transport_request_differential_v1",
  source_owned_identity_provenance_replay: "identity_alias_search_traversal_v1",
  reuse_existing_clean_provider_lego: "chain_terminal_extractor_v1",
};
const MAX_EXECUTED_IMPLEMENTATIONS_PER_EVOLVED_METHOD = 3;

const LLM_ADVISOR_PROFILES = new Set([
  "provider_origin_failover_v1",
  "proven_route_terminal_traversal_v1",
  "chain_terminal_extractor_v1",
  "retained_candidate_replay_v1",
  "player_media_extractor_v1",
  "search_contract_inference_v1",
  "identity_alias_search_traversal_v1",
  "adaptive_runtime_recovery",
]);
const POST_EXHAUSTION_STRATEGIES = {
  provider_transport_gap: [
    { profile: "transport_request_differential_v1", method: "provider-owned-request-differential" },
    { profile: "transport_request_differential_v2", method: "brain-evolved-executable-transition" },
    { profile: "provider_session_bootstrap_replay_v1", method: "provider-owned-session-bootstrap-replay" },
    { profile: "runtime_response_salvage_v1", method: "successful-runtime-response-salvage" },
  ],
  transport_blocked: [
    { profile: "transport_request_differential_v1", method: "provider-owned-request-differential" },
    { profile: "provider_session_bootstrap_replay_v1", method: "provider-owned-session-bootstrap-replay" },
    { profile: "runtime_response_salvage_v1", method: "successful-runtime-response-salvage" },
  ],
  route_proven_gap: [
    { profile: "html_class_token_exact_v1", method: "exact-html-class-token-contract" },
    { profile: "route_transition_graph_v2", method: "same-provider-observed-transition-salvage" },
    { profile: "route_transition_graph_v3", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v4", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v5", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v6", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v7", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v8", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v9", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v10", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v11", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v12", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v13", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v14", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v15", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v16", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v17", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v18", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v19", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v20", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v21", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v22", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v23", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v24", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v25", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v26", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v27", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v28", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v29", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v30", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v31", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v32", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v33", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v34", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v35", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v36", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v37", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v38", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v39", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v40", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v41", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v42", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v43", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v44", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v45", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v46", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v47", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v48", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v49", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v50", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v51", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v52", method: "brain-evolved-executable-transition" },
    { profile: "route_transition_graph_v1", method: "provider-owned-route-transition-graph" },
    { profile: "route_peer_transition_replay_v1", method: "structural-peer-route-transition-replay" },
    { profile: "identity_alias_search_traversal_v1", method: "tmdb-identity-alias-search-traversal" },
    { profile: "runtime_response_salvage_v1", method: "successful-runtime-response-salvage" },
    { profile: "document_request_contract_mining_v1", method: "provider-document-request-contract-mining" },
  ],
  content_identity_gap: [
    { profile: "identity_alias_search_traversal_v1", method: "tmdb-identity-alias-search-traversal" },
    { profile: "search_response_route_binding_v1", method: "search-response-route-binding" },
    { profile: "search_contract_inference_v1", method: "search-contract-inference" },
    { profile: "proven_route_terminal_traversal_v1", method: "identity-safe-route-traversal" },
    { profile: "runtime_response_salvage_v1", method: "successful-runtime-response-salvage" },
    { profile: "document_request_contract_mining_v1", method: "provider-document-request-contract-mining" },
  ],
  chain_terminal_gap: [
    { profile: "terminal_transition_graph_v1", method: "terminal-response-transition-graph" },
    { profile: "terminal_transition_graph_v2", method: "brain-evolved-executable-transition" },
    { profile: "terminal_transition_graph_v3", method: "brain-evolved-executable-transition" },
    { profile: "terminal_transition_graph_v4", method: "brain-evolved-executable-transition" },
    { profile: "terminal_transition_graph_v5", method: "brain-evolved-executable-transition" },
    { profile: "terminal_transition_graph_v6", method: "brain-evolved-executable-transition" },
    { profile: "terminal_transition_graph_v7", method: "brain-evolved-executable-transition" },
    { profile: "terminal_transition_graph_v8", method: "brain-evolved-executable-transition" },
    { profile: "terminal_transition_graph_v9", method: "brain-evolved-executable-transition" },
    { profile: "terminal_transition_graph_v10", method: "brain-evolved-executable-transition" },
    { profile: "terminal_transition_graph_v11", method: "brain-evolved-executable-transition" },
    { profile: "terminal_transition_graph_v12", method: "brain-evolved-executable-transition" },
    { profile: "terminal_transition_graph_v13", method: "brain-evolved-executable-transition" },
    { profile: "terminal_transition_graph_v14", method: "brain-evolved-executable-transition" },
    { profile: "search_response_route_binding_v1", method: "search-response-route-binding" },
    { profile: "terminal_request_program_inference_v1", method: "terminal-request-program-inference" },
    { profile: "runtime_response_salvage_v1", method: "successful-runtime-response-salvage" },
    { profile: "catalogue_inline_token_resolver_v2", method: "brain-evolved-executable-transition" },
    { profile: "document_request_contract_mining_v1", method: "provider-document-request-contract-mining" },
  ],
  candidate_replay_gap: [
    { profile: "candidate_divergence_trace_v1", method: "retained-candidate-divergence-trace" },
    { profile: "candidate_request_program_replay_v1", method: "retained-request-program-replay" },
    { profile: "runtime_response_salvage_v1", method: "successful-runtime-response-salvage" },
    { profile: "identity_alias_search_traversal_v1", method: "tmdb-identity-alias-search-traversal" },
    { profile: "document_request_contract_mining_v1", method: "provider-document-request-contract-mining" },
  ],
  variant_coverage_gap: [
    { profile: "player_protocol_family_replay_v1", method: "multi-player-variant-enumeration" },
    { profile: "media_response_shape_inference_v1", method: "nested-variant-response-inference" },
    { profile: "runtime_response_salvage_v1", method: "successful-runtime-response-salvage" },
    { profile: "document_request_contract_mining_v1", method: "provider-document-request-contract-mining" },
  ],
  media_extraction_gap: [
    { profile: "document_request_contract_mining_v2", method: "scripted-player-request-contract-mining" },
    { profile: "external_player_script_request_bootstrap_v1", method: "brain-evolved-executable-transition" },
    { profile: "player_response_continuation_v1", method: "brain-evolved-executable-transition" },
    { profile: "player_script_request_bootstrap_v1", method: "brain-evolved-executable-transition" },
    { profile: "document_request_contract_mining_v6", method: "brain-evolved-executable-transition" },
    { profile: "document_request_contract_mining_v5", method: "brain-evolved-executable-transition" },
    { profile: "document_request_contract_mining_v4", method: "brain-evolved-executable-transition" },
    { profile: "document_request_contract_mining_v3", method: "brain-evolved-executable-transition" },
    { profile: "provider_session_bootstrap_replay_v1", method: "provider-owned-session-bootstrap-replay" },
    { profile: "player_protocol_family_replay_v1", method: "player-protocol-family-replay" },
    { profile: "media_response_shape_inference_v1", method: "media-response-shape-inference" },
    { profile: "runtime_response_salvage_v1", method: "successful-runtime-response-salvage" },
    { profile: "document_request_contract_mining_v1", method: "provider-document-request-contract-mining" },
  ],
  search_gap: [
    { profile: "html_class_token_exact_v1", method: "exact-html-class-token-contract" },
    { profile: "route_transition_graph_v2", method: "same-provider-observed-transition-salvage" },
    { profile: "search_contract_inference_v1", method: "search-contract-inference" },
    { profile: "search_response_route_binding_v1", method: "search-response-route-binding" },
    { profile: "identity_alias_search_traversal_v1", method: "tmdb-identity-alias-search-traversal" },
    { profile: "runtime_response_salvage_v1", method: "successful-runtime-response-salvage" },
    { profile: "document_request_contract_mining_v1", method: "provider-document-request-contract-mining" },
  ],
};

const EVOLVED_STRATEGY_IMPLEMENTATION_FILES = [
  "scripts/adaptive_runtime/runtime_repair.py",
  "scripts/adaptive_runtime/runtime_recovery_generator.py",
  "scripts/provider_patches/adaptive_runtime_recovery_v5.py",
  "scripts/adaptive_runtime/html_class_token_exact_v1.py",
];

function strategyImplementationFingerprint(profile) {
  const normalized = stringValue(profile).toLowerCase();
  if (!normalized || normalized === "provider_positive_program_replay_v1") return "";
  const hash = crypto.createHash("sha256");
  hash.update("profile-scoped-v2:" + normalized + "\n");
  for (const file of EVOLVED_STRATEGY_IMPLEMENTATION_FILES) {
    try {
      const content = fs.readFileSync(file, "utf8");
      if (file === "scripts/adaptive_runtime/runtime_repair.py") {
        // New sibling code and registry membership cannot resurrect failed
        // v1/v2 strategies. Shared helper changes still affect their hashes.
        hash.update("file:" + file + "\n");
        hash.update(profileRuntimeFingerprintMaterial(content, normalized));
      } else if (file === "scripts/adaptive_runtime/runtime_recovery_generator.py") {
        hash.update("file:" + file + "\n");
        hash.update(profileGeneratorFingerprintMaterial(content, normalized));
      } else if (
        file !== "scripts/adaptive_runtime/html_class_token_exact_v1.py"
        || normalized === "html_class_token_exact_v1"
      ) {
        hash.update("file:" + file + "\n");
        hash.update(content);
      }
    } catch (_error) {
      return "";
    }
  }
  return hash.digest("hex");
}

const LLM_FAILURE_FAMILIES = Object.freeze({
  route_proven_gap: "route-terminal",
  provider_transport_gap: "route-terminal",
  transport_blocked: "route-terminal",
  search_gap: "route-terminal",
  content_identity_gap: "content-identity",
  chain_terminal_gap: "terminal-media",
  media_extraction_gap: "terminal-media",
  variant_coverage_gap: "terminal-media",
  playback_context_gap: "terminal-media",
});

function postExhaustionCandidates(failureClass) {
  const failure = canonicalFailureClass(failureClass);
  const family = LLM_FAILURE_FAMILIES[failure] ?? failure;
  const orderedFailures = [
    failure,
    ...Object.keys(POST_EXHAUSTION_STRATEGIES)
      .filter((candidate) => candidate !== failure && (LLM_FAILURE_FAMILIES[candidate] ?? candidate) === family)
      .sort(),
  ];
  const seenProfiles = new Set();
  const output = [];
  for (const candidateFailure of orderedFailures) {
    for (const row of POST_EXHAUSTION_STRATEGIES[candidateFailure] ?? []) {
      const profile = stringValue(row.profile).toLowerCase();
      if (!profile || seenProfiles.has(profile)) continue;
      seenProfiles.add(profile);
      output.push({ ...row, sourceFailureClass: candidateFailure });
    }
  }
  return output;
}

const META_GAP_PROFILE_BY_FAILURE = Object.freeze({
  route_proven_gap: "proven_route_terminal_traversal_v1",
  provider_transport_gap: "provider_origin_failover_v1",
  transport_blocked: "provider_origin_failover_v1",
  search_gap: "search_contract_inference_v1",
  content_identity_gap: "identity_alias_search_traversal_v1",
  chain_terminal_gap: "chain_terminal_extractor_v1",
  media_extraction_gap: "player_media_extractor_v1",
  variant_coverage_gap: "player_media_extractor_v1",
  playback_context_gap: "player_media_extractor_v1",
  candidate_replay_gap: "retained_candidate_replay_v1",
  unknown_failure: "adaptive_runtime_recovery",
  runtime_contract_drift: "adaptive_runtime_recovery",
});

function metaGapProfileForFailure(failureClass) {
  return META_GAP_PROFILE_BY_FAILURE[canonicalFailureClass(failureClass)] ?? "";
}

function rebindMetaGapExperiment(experiment, failureClass) {
  const current = canonicalFailureClass(failureClass);
  const next = { ...asRecord(experiment) };
  if (current === "provider_transport_gap" || current === "transport_blocked") {
    next.routePolicy = "owned_plus_peer";
    next.recipePolicy = "current_plus_provider";
    next.roleOrder = ["api", "detail", "search", "player", "source", "episode", "other"];
    next.terminalOnly = false;
    next.sessionBootstrap = true;
    next.responseSalvage = true;
    next.documentRequestMining = true;
  } else if (current === "content_identity_gap") {
    next.routePolicy = "owned_plus_peer_generic";
    next.recipePolicy = "current_plus_provider_peer";
    next.roleOrder = ["search", "detail", "api", "episode", "player", "source", "other"];
    next.terminalOnly = false;
    next.aliasSearch = true;
    next.responseSalvage = true;
    next.documentRequestMining = true;
    next.sessionBootstrap = false;
  } else if (current === "route_proven_gap" || current === "search_gap") {
    next.routePolicy = "owned_plus_peer_generic";
    next.recipePolicy = "current_plus_provider_peer";
    next.roleOrder = current === "search_gap"
      ? ["search", "api", "detail", "player", "source", "episode", "other"]
      : ["search", "detail", "api", "episode", "player", "source", "other"];
    next.terminalOnly = false;
    next.aliasSearch = true;
    next.responseSalvage = true;
    next.documentRequestMining = true;
  } else if (
    current === "chain_terminal_gap"
    || current === "media_extraction_gap"
    || current === "variant_coverage_gap"
    || current === "playback_context_gap"
  ) {
    next.routePolicy = current === "playback_context_gap" ? "owned_only" : "owned_plus_peer";
    next.recipePolicy = "current_plus_provider_peer";
    next.roleOrder = ["player", "source", "api", "episode", "detail", "search", "other"];
    next.terminalOnly = true;
    next.responseSalvage = true;
    next.documentRequestMining = true;
    next.maxDepth = Math.max(5, finiteNumber(next.maxDepth, 5));
    next.maxEmbeds = Math.max(28, finiteNumber(next.maxEmbeds, 28));
  } else if (current === "candidate_replay_gap") {
    next.routePolicy = "owned_only";
    next.recipePolicy = "current_plus_provider";
    next.roleOrder = ["player", "api", "source", "detail", "episode", "search", "other"];
    next.terminalOnly = false;
    next.aliasSearch = true;
    next.responseSalvage = true;
    next.documentRequestMining = true;
    next.sessionBootstrap = true;
  } else {
    next.responseSalvage = true;
    next.documentRequestMining = true;
    next.sessionBootstrap = true;
  }
  return next;
}

function rotateMetaGapExperiment(experiment, failureClass, generation) {
  const next = rebindMetaGapExperiment(experiment, failureClass);
  const step = Math.max(0, Math.floor(finiteNumber(generation, 0)));
  if (step === 0) return next;
  const roles = stringArray(next.roleOrder);
  if (roles.length > 1) {
    const rotate = step % roles.length;
    next.roleOrder = [...roles.slice(rotate), ...roles.slice(0, rotate)];
  }
  const current = canonicalFailureClass(failureClass);
  if (current === "provider_transport_gap" || current === "transport_blocked") {
    const routes = ["owned_plus_peer", "owned_only", "owned_plus_peer_generic"];
    const recipes = ["current_plus_provider", "current_plus_provider_peer", "current_only"];
    next.routePolicy = routes[step % routes.length];
    next.recipePolicy = recipes[(step + 1) % recipes.length];
    next.sessionBootstrap = step % 2 === 0 ? true : Boolean(next.sessionBootstrap);
  } else if (current === "content_identity_gap") {
    const routes = ["owned_plus_peer_generic", "owned_only", "owned_plus_peer"];
    const recipes = ["current_plus_provider_peer", "current_plus_provider", "current_only"];
    next.routePolicy = routes[step % routes.length];
    next.recipePolicy = recipes[step % recipes.length];
    next.aliasSearch = true;
    next.terminalOnly = false;
  } else if (current === "route_proven_gap" || current === "search_gap") {
    const routes = ["owned_plus_peer_generic", "owned_plus_peer", "owned_only"];
    const recipes = ["current_plus_provider_peer", "current_plus_provider", "current_only"];
    next.routePolicy = routes[step % routes.length];
    next.recipePolicy = recipes[step % recipes.length];
    next.aliasSearch = true;
  } else if (
    current === "chain_terminal_gap"
    || current === "media_extraction_gap"
    || current === "variant_coverage_gap"
    || current === "playback_context_gap"
  ) {
    next.routePolicy = step % 2 === 0 ? "owned_only" : "owned_plus_peer";
    next.recipePolicy = step % 3 === 0 ? "current_plus_provider_peer" : "current_plus_provider";
    next.terminalOnly = true;
  } else if (current === "candidate_replay_gap") {
    next.routePolicy = step % 2 === 0 ? "owned_only" : "owned_plus_peer";
    next.recipePolicy = step % 3 === 0 ? "current_plus_provider" : "current_plus_provider_peer";
    next.aliasSearch = true;
    next.sessionBootstrap = true;
  } else {
    const routes = ["owned_plus_peer", "owned_plus_peer_generic", "owned_only"];
    const recipes = ["current_plus_provider", "current_plus_provider_peer", "current_only"];
    next.routePolicy = routes[step % routes.length];
    next.recipePolicy = recipes[step % recipes.length];
    next.aliasSearch = step % 2 === 1 || Boolean(next.aliasSearch);
    next.sessionBootstrap = step % 2 === 0 || Boolean(next.sessionBootstrap);
  }
  next.maxDepth = Math.min(6, Math.max(2, finiteNumber(next.maxDepth, 4) + Math.floor(step / 4)));
  next.maxPages = Math.min(36, Math.max(6, finiteNumber(next.maxPages, 18) + (step % 4) * 2));
  next.maxEmbeds = Math.min(36, Math.max(6, finiteNumber(next.maxEmbeds, 16) + (step % 5)));
  next.maxRecipePasses = Math.min(6, Math.max(1, finiteNumber(next.maxRecipePasses, 4) + Math.floor(step / 5)));
  return next;
}

const output = {
  schemaVersion: 2,
  brainVersion: BRAIN_CONTROL_PLANE_VERSION,
  mode: stringValue(input.mode, "quick"),
  plannerErrors: 0,
  runtimeCompatibility: {
    matrixVersion: runtimeCompatibility.matrixVersion,
    supportedCapabilities: runtimeCompatibility.supportedCapabilities,
    invalidCapabilities: runtimeCompatibility.invalidCapabilities,
    clients: runtimeCompatibility.clients,
  },
  plans: {},
};

for (const rawItem of asArray(input.items)) {
  const item = asRecord(rawItem);
  const key = stringValue(item.key);
  if (!key) continue;
  try {
    output.plans[key] = buildPlan(item);
  } catch (error) {
    output.plannerErrors += 1;
    output.plans[key] = deferredPlannerError(item, error);
  }
}

process.stdout.write(JSON.stringify(output));

function causalStrategyProfile(failureClass, variant, generation, finalVariant) {
  if (finiteNumber(variant, -1) !== finiteNumber(finalVariant, -2)) return "";
  const base = {
    provider_transport_gap: "provider_origin_failover_v1",
    route_proven_gap: "proven_route_terminal_traversal_v1",
    content_identity_gap: "identity_alias_search_traversal_v1",
    chain_terminal_gap: "chain_terminal_extractor_v1",
    candidate_replay_gap: "retained_candidate_replay_v1",
    media_extraction_gap: "player_media_extractor_v1",
    variant_coverage_gap: "player_media_extractor_v1",
  }[stringValue(failureClass).toLowerCase()];
  if (!base) return "";
  const currentGeneration = Math.max(1, finiteNumber(generation, 1));
  return currentGeneration <= 2 ? base : `${base}_g${currentGeneration}`;
}

function generationProfile(base, generation) {
  if (!base) return "";
  const currentGeneration = Math.max(1, finiteNumber(generation, 1));
  return currentGeneration <= 2 ? base : `${base}_g${currentGeneration}`;
}

function historicalStrategyHint(providerId, failureClass, generation, memoryRows, rotateEvery) {
  const provider = stringValue(providerId).toLowerCase();
  const failure = stringValue(failureClass).toLowerCase();
  const candidates = historicalSolutions
    .filter((row) => {
      if (stringValue(row.failureClass).toLowerCase() !== failure) return false;
      const providers = stringArray(row.providers).map((value) => value.toLowerCase());
      return providers.length === 0 || providers.includes("global") || providers.includes(provider);
    })
    .map((row) => ({
      caseId: stringValue(row.id),
      solutionClass: stringValue(row.solutionClass).toLowerCase(),
      providerSpecific: stringArray(row.providers).map((value) => value.toLowerCase()).includes(provider),
    }))
    .filter((row) => Boolean(HISTORICAL_SOLUTION_PROFILES[row.solutionClass]))
    .sort((a, b) => Number(b.providerSpecific) - Number(a.providerSpecific) || a.caseId.localeCompare(b.caseId));
  for (const row of candidates) {
    const profile = generationProfile(HISTORICAL_SOLUTION_PROFILES[row.solutionClass], generation);
    const alreadyFailed = memoryRows.some((memory) => (
      stringValue(memory.profile) === profile
      && Math.max(0, finiteNumber(memory.consecutiveFailures, 0)) >= rotateEvery
    ));
    if (!alreadyFailed) return { profile, caseId: row.caseId, solutionClass: row.solutionClass };
  }
  return { profile: "", caseId: "", solutionClass: "" };
}

function experimentExplorationReason(memory) {
  const row = asRecord(memory);
  const execution = asRecord(row.lastExecutionEvidence);
  return stringValue(execution.explorationReason || row.lastReason).toLowerCase();
}

function postExhaustionStrategyHint(failureClass, memoryRows, rotateEvery, preferredProfile = "", sourceEligibility = {}, attemptRows = memoryRows) {
  const failure = canonicalFailureClass(failureClass);
  const candidates = postExhaustionCandidates(failure);
  const preferred = stringValue(preferredProfile).toLowerCase();
  const methodByProfile = new Map(candidates.map((row) => [
    stringValue(row.profile).toLowerCase(),
    stringValue(row.method).toLowerCase(),
  ]));
  const evolvedMethodProfiles = new Set(
    candidates
      .filter((row) => stringValue(row.method).toLowerCase() === "brain-evolved-executable-transition")
      .map((row) => stringValue(row.profile).toLowerCase()),
  );
  const executedEvolvedImplementations = new Set(
    memoryRows
      .filter((memory) => {
        const profile = stringValue(memory.profile).toLowerCase();
        const outcome = stringValue(memory.lastOutcome).toLowerCase();
        return (
          evolvedMethodProfiles.has(profile)
          && methodByProfile.get(profile) === "brain-evolved-executable-transition"
          && memory.executionObserved === true
          && outcome !== "profile_unavailable"
          && outcome !== "not_generated"
          && Math.max(0, finiteNumber(memory.consecutiveFailures, 0)) >= rotateEvery
        );
      })
      .map((memory) => stringValue(memory.profile).toLowerCase()),
  );
  const evolvedMethodExhausted = (
    executedEvolvedImplementations.size >= MAX_EXECUTED_IMPLEMENTATIONS_PER_EVOLVED_METHOD
  );
  // A freshly promoted Brain executor must actually be tried on the
  // representative. Never permit arbitrary/provider-specific profiles:
  // preference applies only to an installed, causally eligible candidate.
  const preferredInstalled = candidates.some((row) => row.profile === preferred);
  const requestAmplificationStall = (
    ["route_proven_gap", "search_gap", "media_extraction_gap", "content_identity_gap"].includes(failure)
    && memoryRows.some((memory) => (
      memory.executionObserved === true
      && canonicalFailureClass(memory.failureClass) === failure
      && (
        experimentExplorationReason(memory)
          === "exploration_request_amplification_without_frontier"
        || (
          stringValue(memory.profile).toLowerCase() === "adaptive_runtime_recovery"
          && Math.max(0, finiteNumber(memory.consecutiveFailures, 0)) >= rotateEvery
          && experimentExplorationReason(memory) === "exploration_no_causal_evidence_gain"
        )
      )
    ))
  );
  const stallPriority = new Map([
    // At player/media depth, request amplification without frontier is a direct
    // signal to inspect the scripted request contract before issuing more
    // traversal/player requests. Route/search families do not expose v2, so
    // their existing salvage -> document ordering is preserved.
    ["document_request_contract_mining_v2", 0],
    ["runtime_response_salvage_v1", 1],
    ["document_request_contract_mining_v1", 2],
  ]);
  const stallOrdered = (rows) => rows
    .map((row, originalIndex) => ({ row, originalIndex }))
    .sort((left, right) => (
      (stallPriority.get(left.row.profile) ?? 100)
      - (stallPriority.get(right.row.profile) ?? 100)
      || left.originalIndex - right.originalIndex
    ))
    .map(({ row }) => row);
  const preferredRows = candidates.filter((row) => row.profile === preferred);
  const fallbackRows = candidates.filter((row) => row.profile !== preferred);
  const ordered = preferredInstalled
    ? [
        ...preferredRows,
        ...(requestAmplificationStall ? stallOrdered(fallbackRows) : fallbackRows),
      ]
    : requestAmplificationStall
      ? stallOrdered(candidates)
      : candidates;
  for (let index = 0; index < ordered.length; index += 1) {
    const row = ordered[index];
    // A new version number is not a new causal method. After three distinct
    // executed implementations of the generic evolved-transition method fail,
    // rotate to another tool/strategy family. An explicitly FORCE-promoted
    // preferred profile still gets its one representative replay.
    if (
      row.profile !== preferred
      && stringValue(row.method).toLowerCase() === "brain-evolved-executable-transition"
      && evolvedMethodExhausted
    ) continue;
    // A named HTML parser Lego is not an executable hypothesis unless the
    // exact currently staged source contains its known defect. Historical
    // family memory / causal classification cannot create applicability.
    // Other already-installed strategies may still be tried normally.
    // A Learning handoff reporting UNFETCHED player scripts cannot jump to
    // response continuation merely because the bootstrap implementation has
    // negative memory. Only an observed script fetch may request continuation.
    if (row.profile === "player_response_continuation_v1"
        && sourceEligibility.blockUnfetchedScriptContinuation === true) continue;
    if (row.profile === "html_class_token_exact_v1"
        && sourceEligibility.exactHtmlTokenSource !== true) continue;
    if (row.profile === "search_response_route_binding_v1"
        && sourceEligibility.structuredSearchResponseBinding !== true) continue;
    const implementationFingerprint = strategyImplementationFingerprint(row.profile);
    const attemptedWithoutCausalExercise = attemptRows.some((memory) => {
      if (
        stringValue(memory.profile) !== row.profile
        || memory.executionObserved !== true
        || memory.causalExerciseObserved !== false
      ) return false;
      const outcome = stringValue(memory.lastOutcome).toLowerCase();
      if (outcome === "not_generated" || outcome === "profile_unavailable") return false;
      const previous = stringValue(memory.strategyImplementationFingerprint).toLowerCase();
      return (
        /^[0-9a-f]{64}$/.test(previous)
        && /^[0-9a-f]{64}$/.test(implementationFingerprint)
        && previous === implementationFingerprint
      );
    });
    const alreadyFailed = attemptedWithoutCausalExercise || memoryRows.some((memory) => {
      if (
        stringValue(memory.profile) !== row.profile
        || Math.max(0, finiteNumber(memory.consecutiveFailures, 0)) < rotateEvery
      ) return false;
      // A profile that never produced child bytes was NOT executed. It
      // must not poison genuine execution-negative memory, even when older
      // runners wrongly persisted executionObserved=true. Still rotate away
      // from an unchanged generator after a bounded generation failure.
      const outcome = stringValue(memory.lastOutcome).toLowerCase();
      if (outcome === "not_generated") {
        const previous = stringValue(memory.strategyImplementationFingerprint).toLowerCase();
        return /^[0-9a-f]{64}$/.test(previous) && previous === implementationFingerprint;
      }
      if (outcome === "profile_unavailable") return false;
      if (memory.executionObserved !== true) return false;
      const previous = stringValue(memory.strategyImplementationFingerprint).toLowerCase();
      // Executed negatives are implementation-specific now that fingerprints
      // are profile-scoped. The same exact bytes stay blocked; a materially
      // evolved implementation may run once without inventing a numeric-clone
      // strategy id. Legacy executed negatives without a trustworthy scoped
      // fingerprint remain fail-closed.
      if (/^[0-9a-f]{64}$/.test(previous) && /^[0-9a-f]{64}$/.test(implementationFingerprint)) {
        return previous === implementationFingerprint;
      }
      return true;
    });
    if (!alreadyFailed) {
      return {
        profile: row.profile,
        method: row.method,
        index,
        sourceFailureClass: stringValue(row.sourceFailureClass || failure),
        strategyImplementationFingerprint: implementationFingerprint,
      };
    }
  }
  return { profile: "", method: "", index: -1, sourceFailureClass: "", strategyImplementationFingerprint: "" };
}


function playerResponseContinuationHistoricalAttestation(providerId, parentSha256) {
  // Prior SOURCE-GENERATED player HTML is scheduling evidence for one bounded
  // continuation replay. Exact-parent evidence is strongest. A deterministic
  // ProviderBase rematerialization may authorize ONE sandbox replay for the
  // same provider on exact current published bytes; it transfers no playback
  // or publication authority.
  const parent = stringValue(parentSha256).toLowerCase();
  if (!/^[0-9a-f]{64}$/.test(parent) || !providerId) {
    return { attested: false, scope: "" };
  }
  let names = [];
  try {
    names = fs.readdirSync("automation")
      .filter((name) => /^provider-brain-repair-[0-9]{8,18}\.json$/.test(name))
      .sort((a, b) => Number(b.match(/[0-9]{8,18}/)?.[0] || 0) - Number(a.match(/[0-9]{8,18}/)?.[0] || 0))
      .slice(0, 128);
  } catch (_error) { return { attested: false, scope: "" }; }
  let sameProviderAttested = false;
  for (const name of names) {
    let report;
    try { report = JSON.parse(fs.readFileSync("automation/" + name, "utf8")); }
    catch (_error) { continue; }
    if (!isRecord(report) || finiteNumber(report.acceptedRepairCount, -1) !== 0) continue;
    const identity = asRecord(report.experienceMemory);
    const runId = name.match(/[0-9]{8,18}/)?.[0] || "";
    if (stringValue(identity.sourceRunId) !== runId + "-pre-repair"
      || stringValue(report.sourceCensusRunId) !== identity.sourceRunId
      || !/^[0-9a-f]{40}$/.test(stringValue(identity.sourceSha).toLowerCase())
      || !stringArray(report.selectedProviders).some((id) => id.toLowerCase() === providerId)
      || !stringArray(report.deferredLearningProviders).some((id) => id.toLowerCase() === providerId)) continue;
    const hint = asRecord(asRecord(report.learningPreferredHandoffs)[providerId]);
    if (hint.proofAuthority !== false || hint.publicationAuthority !== false
      || stringValue(hint.failureClass) !== "media_extraction_gap"
      || stringValue(hint.deepestStage) !== "player"
      || stringValue(hint.profile) !== "document_request_contract_mining_v2"
      || stringValue(hint.sourceProfile) !== "external_player_script_request_bootstrap_v1"
      || finiteNumber(hint.successfulPlayerResponseCount, 0) <= 0
      || finiteNumber(hint.successfulPlayerResponseDelta, 0) <= 0
      || finiteNumber(hint.providerRequestDelta, 0) <= 0
      || !stringArray(hint.playerResponseKinds).includes("html")) continue;
    for (const wave of asArray(report.waves)) {
      for (const batch of asArray(asRecord(wave).batches)) {
        if (!isRecord(batch) || batch.causalProgressObserved !== true
          || !stringArray(batch.providers).some((id) => id.toLowerCase() === providerId)) continue;
        const brain = asRecord(batch.brain);
        const bounded = asRecord(asRecord(brain.learningPreferredHandoffs)[providerId]);
        if (stringValue(bounded.profile) !== stringValue(hint.profile)
          || finiteNumber(bounded.successfulPlayerResponseDelta, 0)
            !== finiteNumber(hint.successfulPlayerResponseDelta, 0)) continue;
        const attempts = asArray(brain.attemptDiagnostics).filter(isRecord);
        const generated = new Map();
        for (const row of attempts) {
          if (stringValue(row.provider).toLowerCase() !== providerId
            || stringValue(row.phase) !== "attempts"
            || stringValue(row.status) !== "generated"
            || stringValue(row.profile) !== hint.sourceProfile) continue;
          const generatedParent = stringValue(row.parentSha256).toLowerCase();
          const repair = stringValue(row.repairSha256).toLowerCase();
          if (/^[0-9a-f]{64}$/.test(generatedParent)
            && /^[0-9a-f]{64}$/.test(repair)) {
            generated.set(repair, generatedParent);
          }
        }
        for (const row of attempts) {
          if (stringValue(row.provider).toLowerCase() !== providerId
            || stringValue(row.phase) !== "exploration_progress"
            || stringValue(row.profile) !== hint.sourceProfile) continue;
          const repair = stringValue(row.repairSha256).toLowerCase();
          if (!generated.has(repair)) continue;
          if (generated.get(repair) === parent) {
            return { attested: true, scope: "exact-parent" };
          }
          sameProviderAttested = true;
        }
      }
    }
  }
  return sameProviderAttested
    ? { attested: true, scope: "same-provider-rematerialized" }
    : { attested: false, scope: "" };
}

function canonicalFailureClass(value) {
  return stringValue(value).toLowerCase().replaceAll("-", "_");
}

function llmFailureCompatibility(guidanceFailure, currentFailure) {
  const source = canonicalFailureClass(guidanceFailure);
  const current = canonicalFailureClass(currentFailure);
  if (!source) return "unspecified";
  if (source === current) return "exact";
  const sourceFamily = LLM_FAILURE_FAMILIES[source] ?? "";
  const currentFamily = LLM_FAILURE_FAMILIES[current] ?? "";
  return sourceFamily && sourceFamily === currentFamily ? "family" : "";
}

// Rebound meta-gap programs cross the Python/Node Brain boundary. Python's
// experiment_fingerprint() hashes sorted JSON keys; insertion-order JSON here
// incorrectly assigns a different fingerprint to the SAME executable program,
// so negative memory can be evaded by a mere causal-class rebound.
function canonicalPublicExperimentFingerprint(experiment) {
  const ordered = Object.fromEntries(
    Object.keys(experiment).sort().map((key) => [key, experiment[key]]),
  );
  return crypto.createHash("sha256").update(JSON.stringify(ordered)).digest("hex");
}

function llmAdvisorStrategyHint(providerId, failureClass, memoryRows, rotateEvery, allowMetaGap = true) {
  const provider = stringValue(providerId).toLowerCase();
  const failure = canonicalFailureClass(failureClass);
  const metaGapProfile = allowMetaGap ? metaGapProfileForFailure(failure) : "";
  // Keep every advisor source on the same causal-executor budget as the
  // deterministic meta-gap synthesizer. A fresh LLM/persistent fingerprint
  // must not reopen an executor family that already consumed three genuinely
  // executed hypotheses under the same provider + causal failure family.
  const maxExecutedFingerprintsPerProfile = 3;
  const profileCausallyExhausted = (profile) => {
    const fingerprints = new Set(
      memoryRows
        .filter((memory) => (
          stringValue(memory.profile).toLowerCase() === profile
          && memory.executionObserved === true
          && (
            Math.max(0, finiteNumber(memory.consecutiveFailures, 0)) > 0
            || Math.max(0, finiteNumber(memory.failures, 0)) > 0
            || Math.max(0, finiteNumber(memory.progresses, 0)) > 0
          )
        ))
        .map((memory) => stringValue(memory.llmAdvisorExperimentFingerprint).toLowerCase())
        .filter((fingerprint) => /^[0-9a-f]{64}$/.test(fingerprint)),
    );
    return fingerprints.size >= maxExecutedFingerprintsPerProfile;
  };
  const rows = llmGuidance
    .map((row) => {
      const guidanceKind = stringValue(row.guidanceKind).toLowerCase();
      const declaredProfile = stringValue(row.profile).toLowerCase();
      const declaredCompatibility = llmFailureCompatibility(row.failureClass, failure);
      const preserveDeclaredMetaProfile = (
        guidanceKind === "meta-gap-synthesis"
        && (declaredCompatibility === "exact" || declaredCompatibility === "family")
        && LLM_ADVISOR_PROFILES.has(declaredProfile)
      );
      // An exact synthesized hypothesis already represents the Brain's chosen
      // executable composition. Rebinding it here mutates the experiment after
      // synthesis, breaking fingerprint/provenance and making Learning measure
      // different bytes/logic than it selected. Rebind only when the causal
      // failure class has actually drifted and the prior must be adapted.
      const metaGapRebound = (
        guidanceKind === "meta-gap-synthesis"
        && Boolean(metaGapProfile)
        && declaredCompatibility !== "exact"
      );
      return {
        ...row,
        // Learning may deliberately rotate to another sandboxed executor after
        // bounded failures. Preserve that executor across a failure-class drift
        // inside the same causal family; only cross-family stale guidance is
        // rebound to the current class's canonical executor.
        profile: metaGapRebound
          ? (preserveDeclaredMetaProfile ? declaredProfile : metaGapProfile)
          : row.profile,
        failureCompatibility: metaGapRebound
          ? (
              preserveDeclaredMetaProfile && declaredCompatibility === "exact"
                ? "exact"
                : "exact-rebound"
            )
          : declaredCompatibility,
        metaGapRebound,
        preserveDeclaredMetaProfile,
      };
    })
    .filter((row) => {
      const confidence = finiteNumber(row.confidence, 0);
      return (
        stringValue(row.providerId).toLowerCase() === provider
        && stringValue(row.targetLayer).toLowerCase() === "provider"
        && row.priorOnly === true
        && (allowMetaGap || stringValue(row.guidanceKind).toLowerCase() !== "meta-gap-synthesis")
        && confidence >= 0.80
        && LLM_ADVISOR_PROFILES.has(stringValue(row.profile).toLowerCase())
        && Boolean(row.failureCompatibility)
        && (!row.localForceAmbiguous || row.failureCompatibility === "exact")
        && (row.failureCompatibility !== "family" || confidence >= 0.90)
      );
    })
    .sort((a, b) => (
      Number(b.failureCompatibility === "exact") - Number(a.failureCompatibility === "exact")
      || Number(b.failureCompatibility === "exact-rebound") - Number(a.failureCompatibility === "exact-rebound")
      || finiteNumber(b.confidence, 0) - finiteNumber(a.confidence, 0)
    ));

  const failedFingerprint = (profile, experimentFingerprint) => memoryRows.some((memory) => {
    if (
      stringValue(memory.profile).toLowerCase() !== profile
      || Math.max(0, finiteNumber(memory.consecutiveFailures, 0)) < rotateEvery
    ) return false;
    const remembered = stringValue(memory.llmAdvisorExperimentFingerprint).toLowerCase();
    return experimentFingerprint ? remembered === experimentFingerprint : !remembered;
  });

  for (const row of rows) {
    const profile = stringValue(row.profile).toLowerCase();
    if (profileCausallyExhausted(profile)) continue;
    if (row.metaGapRebound) {
      // One meta-gap guidance row is a bounded executor hypothesis, not a
      // license to generate an unbounded parameter search. After a full causal
      // batch worth of distinct executed fingerprints, return control to
      // Learning so it can rotate executor family.
      const maxMetaGapRotations = 3;
      for (let generation = 0; generation < maxMetaGapRotations; generation += 1) {
        const experiment = rotateMetaGapExperiment(row.experiment, failure, generation);
        const experimentFingerprint = canonicalPublicExperimentFingerprint(experiment);
        if (failedFingerprint(profile, experimentFingerprint)) continue;
        return {
          profile,
          strategy: stringValue(row.strategy).toLowerCase(),
          confidence: finiteNumber(row.confidence, 0),
          sourceFailureClass: failure,
          failureCompatibility: row.failureCompatibility,
          experiment,
          experimentFingerprint,
          guidanceKind: stringValue(row.guidanceKind),
          localForceAmbiguous: row.localForceAmbiguous === true,
          metaGapRebound: true,
          metaGapGeneration: generation,
        };
      }
      continue;
    }

    const experiment = asRecord(row.experiment);
    const fingerprintRaw = stringValue(row.experimentFingerprint).toLowerCase();
    const experimentFingerprint = /^[0-9a-f]{64}$/.test(fingerprintRaw) ? fingerprintRaw : "";
    if (failedFingerprint(profile, experimentFingerprint)) continue;
    return {
      profile,
      strategy: stringValue(row.strategy).toLowerCase(),
      confidence: finiteNumber(row.confidence, 0),
      sourceFailureClass: canonicalFailureClass(row.failureClass),
      failureCompatibility: row.failureCompatibility,
      experiment,
      experimentFingerprint,
      guidanceKind: stringValue(row.guidanceKind),
      localForceAmbiguous: row.localForceAmbiguous === true,
      metaGapRebound: false,
      metaGapGeneration: 0,
    };
  }
  return {
    profile: "",
    strategy: "",
    confidence: 0,
    sourceFailureClass: "",
    failureCompatibility: "",
    experiment: {},
    experimentFingerprint: "",
    guidanceKind: "",
    localForceAmbiguous: false,
    metaGapRebound: false,
    metaGapGeneration: -1,
  };
}

function providerPositiveProgramReplayHint(reusableSkills, memoryRows, rotateEvery) {
  const profile = "provider_positive_program_replay_v1";
  const strictPrograms = reusableSkills.filter(
    (skill) => skill.sameProviderPositiveProgram === true,
  );
  if (!strictPrograms.length) {
    return { profile: "", method: "", index: -1, positiveProgramFingerprint: "" };
  }
  const fingerprints = [...new Set(
    strictPrograms
      .map((skill) => stringValue(skill.positiveProgramFingerprint).toLowerCase())
      .filter((value) => /^[0-9a-f]{64}$/.test(value)),
  )].sort();
  // Every same-provider positive skill is projected from the same durable
  // provider program set, so one aggregate fingerprint is expected. Keep a
  // deterministic aggregate if older mixed skill state temporarily exposes
  // more than one value rather than falling back to profile-wide suppression.
  const positiveProgramFingerprint = fingerprints.length === 1
    ? fingerprints[0]
    : fingerprints.length > 1
      ? fingerprints.join(":")
      : "";
  const alreadyFailed = memoryRows.some((memory) => (
    stringValue(memory.profile) === profile
    && Math.max(0, finiteNumber(memory.consecutiveFailures, 0)) >= rotateEvery
    && (
      !positiveProgramFingerprint
      || stringValue(memory.positiveProgramFingerprint).toLowerCase() === positiveProgramFingerprint
    )
  ));
  if (alreadyFailed) {
    return { profile: "", method: "", index: -1, positiveProgramFingerprint };
  }
  return {
    profile,
    method: "strict-same-provider-positive-program-replay",
    index: -1,
    positiveProgramFingerprint,
  };
}

function memoryAppliesToParent(row, candidate) {
  const currentSha = stringValue(candidate.parentArtifactSha256).toLowerCase();
  const currentAuthority = stringValue(candidate.parentAuthority).toLowerCase();
  const rememberedSha = stringValue(row.parentArtifactSha256).toLowerCase();
  const shaOk = (value) => /^[0-9a-f]{64}$/.test(value);
  if (currentAuthority === "published-exact-current-bytes" && shaOk(currentSha)) {
    return shaOk(rememberedSha) && rememberedSha === currentSha;
  }
  if (shaOk(currentSha) && shaOk(rememberedSha)) {
    return currentSha === rememberedSha;
  }
  return true;
}


/* NIAKVIO_EXACT_PARENT_PLAYER_FRONTIER_HYPOTHESIS_V1
   The current published source may still yield zero streams even though an
   independently executed Brain child reached a successful HTML player. Use
   exact-parent diagnostic telemetry to rotate the NEXT sandbox hypothesis.
   Child discovery is not playback, correct-work identity, or publication
   evidence; do not infer a playable stream from a 2xx or source URL. */
function exactParentPlayerFrontierHypothesis(providerId, candidate, memoryRows) {
  const parent = stringValue(candidate.parentArtifactSha256).toLowerCase();
  const authority = stringValue(candidate.parentAuthority).toLowerCase();
  if (!/^[0-9a-f]{64}$/.test(parent)
      || !["published-exact-current-bytes", "published-exact-current-candidate"].includes(authority)) return false;
  return memoryRows.some((row) => {
    if (stringValue(row.providerId).toLowerCase() !== providerId
        || stringValue(row.parentArtifactSha256).toLowerCase() !== parent
        || row.executionObserved !== true || row.causalExerciseObserved !== true
        || stringValue(row.lastOutcome).toLowerCase() !== "exploration_progress_nonpublishable"
        || canonicalFailureClass(row.failureClass) !== "unknown_failure") return false;
    const summary = asRecord(row.networkExecutionSummary);
    const execution = asRecord(row.lastExecutionEvidence);
    return stringValue(summary.deepestStage).toLowerCase() === "player"
      && finiteNumber(summary.successfulPlayerResponseCount, 0) > 0
      && stringArray(summary.playerResponseKinds).includes("html")
      && stringValue(execution.explorationReason).includes("provider-frontier:player")
      && Number.isInteger(execution.identityContradictionsBefore)
      && execution.identityContradictionsBefore === 0
      && Number.isInteger(execution.identityContradictionsAfter)
      && execution.identityContradictionsAfter === 0
      && execution.streamsReturnedBefore === 0
      && execution.streamsReturnedAfter === 0
      && execution.streamsPlayableAfter === 0;
  });
}

function executionOutcomeIdentityFrontier(providerId, candidate, memoryRows) {
  const provider = stringValue(providerId).toLowerCase();
  const candidates = [];
  for (const row of memoryRows) {
    if (
      stringValue(row.providerId).toLowerCase() !== provider
      || !memoryAppliesToParent(row, candidate)
      || row.executionObserved !== true
      || !["rejected", "exploration_progress_nonpublishable"].includes(stringValue(row.lastOutcome).toLowerCase())
    ) continue;
    const observed = asRecord(row.lastExecutionEvidence);
    const streamsBefore = Math.max(0, finiteNumber(observed.streamsReturnedBefore, 0));
    const streamsAfter = Math.max(0, finiteNumber(observed.streamsReturnedAfter, 0));
    const playableAfter = Math.max(0, finiteNumber(observed.streamsPlayableAfter, 0));
    const identityBefore = Math.max(0, finiteNumber(observed.identityContradictionsBefore, 0));
    const identityAfter = Math.max(0, finiteNumber(observed.identityContradictionsAfter, 0));
    if (
      streamsAfter > streamsBefore
      && streamsAfter > 0
      && playableAfter === 0
      && identityAfter > identityBefore
    ) {
      const observedAtMs = Date.parse(stringValue(row.lastObservedAt));
      candidates.push({
        row,
        streamsBefore,
        streamsAfter,
        identityBefore,
        identityAfter,
        runId: Math.max(0, finiteNumber(row.lastObservedRunId, 0)),
        observedAtMs: Number.isFinite(observedAtMs) ? observedAtMs : 0,
        implementationFingerprint: stringValue(row.strategyImplementationFingerprint).toLowerCase(),
      });
    }
  }
  if (candidates.length > 0) {
    // Retention order is provider-fair, not chronological. Select the frontier
    // explicitly so JSON order cannot become hidden causal authority.
    candidates.sort((a, b) => (
      b.runId - a.runId
      || b.observedAtMs - a.observedAtMs
      || Number(Boolean(b.implementationFingerprint)) - Number(Boolean(a.implementationFingerprint))
      || (b.identityAfter - b.identityBefore) - (a.identityAfter - a.identityBefore)
      || (b.streamsAfter - b.streamsBefore) - (a.streamsAfter - a.streamsBefore)
      || stringValue(a.row.profile).localeCompare(stringValue(b.row.profile))
      || a.implementationFingerprint.localeCompare(b.implementationFingerprint)
    ));
    const selected = candidates[0];
    return {
      applied: true,
      profile: stringValue(selected.row.profile).toLowerCase(),
      streamsBefore: selected.streamsBefore,
      streamsAfter: selected.streamsAfter,
      identityBefore: selected.identityBefore,
      identityAfter: selected.identityAfter,
      explorationReason: stringValue(asRecord(selected.row.lastExecutionEvidence).explorationReason).toLowerCase(),
    };
  }
  return {
    applied: false, profile: "", streamsBefore: 0, streamsAfter: 0,
    identityBefore: 0, identityAfter: 0, explorationReason: "",
  };
}

function buildPlan(item) {
  const candidate = asRecord(item.candidate);
  const result = asRecord(item.result);
  const state = asRecord(item.state);
  const providerId = stringValue(candidate.canonical_id ?? candidate.upstream_id).toLowerCase();
  const evidence = applyCensusPrior(deriveEvidence(candidate, result), candidate);
  evidence.failureClass = classifyFailure(evidence);
  const derivedFailureClass = canonicalFailureClass(evidence.failureClass);
  const executionOutcomeFrontier = executionOutcomeIdentityFrontier(
    providerId, candidate, negativeMemory,
  );
  // A child that creates streams only by introducing identity contradictions is
  // a rejected implementation, not evidence that the unchanged parent bytes
  // have become an identity failure. Cumulative composition also refuses such
  // regressions as seeds, so reclassifying the parent here would chase a defect
  // that exists only in discarded child bytes. Current-parent wrong-content
  // remains classified normally by deriveEvidence()/classifyFailure().
  const executionOutcomeFailureApplied = false;
  const learningCausalFailureClass = learningMode
    ? canonicalFailureClass(input.learningCausalFailureClass)
    : "";
  const learningCausalFailureRefinable = new Set([
    "unknown_failure",
    // Exact Learning causal follow-up may observe dozens of successful provider
    // requests through player depth while a later local probe is transiently
    // relabelled transport. Do not reset the experiment family/generation in
    // that case: the causal channel is bounded to media_extraction_gap below
    // and carries no proof/publication authority.
    "provider_transport_gap",
    "transport_blocked",
    "route_proven_gap",
    "search_gap",
    "chain_terminal_gap",
    "media_extraction_gap",
  ]);
  const learningCausalFailureApplied = Boolean(
    learningCausalFailureClass === "media_extraction_gap"
    && learningCausalFailureRefinable.has(derivedFailureClass)
  );
  if (learningCausalFailureApplied) {
    // planRepair() deliberately re-runs classifyFailure(evidence). Its supported
    // causal override channel is forcedFailureClass, so carry the exact-parent
    // Learning refinement through that canonical boundary instead of only
    // changing a presentation field that classifyFailure will ignore.
    evidence.failureClass = learningCausalFailureClass;
    evidence.forcedFailureClass = learningCausalFailureClass;
  }
  // A real explored child crossed from episode/search to a 2xx HTML reader,
  // while the published parent still yielded zero streams. The old unknown
  // failure repeatedly selected traversal, never the missing terminal method.
  // This is a one-shot, exact-provider/parent sandbox hypothesis only; no
  // repair, media, identity, or publication authority is transferred.
  const sourcePlayerFrontierHypothesisReady = Boolean(
    explorationMode && !learningCausalFailureApplied
    && ["unknown_failure", "route_proven_gap", "search_gap", "chain_terminal_gap"].includes(derivedFailureClass)
    && stringValue(result.status).toLowerCase() === "no_streams"
    && exactParentPlayerFrontierHypothesis(providerId, candidate, negativeMemory)
  );
  if (sourcePlayerFrontierHypothesisReady) {
    evidence.failureClass = "media_extraction_gap";
    evidence.forcedFailureClass = "media_extraction_gap";
    evidence.observedPipelineStage = "player";
  }
  const rawResultEvidence = asRecord(result.evidence);
  const requiredTargetCategories = [...new Set(
    stringArray(rawResultEvidence.required_fixture_categories)
      .map((value) => value.toLowerCase())
      .filter((value) => ["movie", "tv", "anime"].includes(value)),
  )];
  const healthyTargetCategories = new Set(
    stringArray(rawResultEvidence.healthy_fixture_categories)
      .map((value) => value.toLowerCase())
      .filter((value) => ["movie", "tv", "anime"].includes(value)),
  );
  const identityUnverifiedCategories = new Set(
    asArray(result.tests)
      .filter(isRecord)
      .filter((row) => (
        finiteNumber(row.streams_playable, 0) > 0
        && finiteNumber(row.identity_verified_streams, 0) === 0
        && finiteNumber(row.identity_unverified_streams, 0) > 0
        && finiteNumber(row.identity_contradiction_count, 0) === 0
        && finiteNumber(row.duration_identity_mismatch_count, 0) === 0
      ))
      .map((row) => {
        const fixture = asRecord(row.fixture);
        return stringValue(fixture.category ?? fixture.mediaType).toLowerCase();
      })
      .filter(Boolean),
  );
  const identityUnverifiedAggregate = (
    finiteNumber(rawResultEvidence.identity_verified_streams, 0) === 0
    && finiteNumber(rawResultEvidence.identity_unverified_streams, 0) > 0
  );
  const targetCategories = requiredTargetCategories.filter(
    (value) => (
      !healthyTargetCategories.has(value)
      || identityUnverifiedAggregate
      || identityUnverifiedCategories.has(value)
    ),
  );
  const signature = evidenceSignature(evidence);
  const experiencePrior = asRecord(candidate.experiencePrior);
  const structuredExperiencePriorPresent = (
    experiencePrior.role === "provider-repair-experience-prior"
    && experiencePrior.proofAuthority === false
    && experiencePrior.executionAuthority === false
  );
  const structuredSearchTransitionGapEligible = (
    structuredExperiencePriorPresent
    && canonicalFailureClass(evidence.failureClass) === "chain_terminal_gap"
    && experiencePrior.structuredSearchRecipePresent === true
    && experiencePrior.terminalRecipePresent !== true
    && experiencePrior.providerValuePlanPresent !== true
  );
  const capabilityStrategy = stringValue(asRecord(asRecord(providerOverrides.provider_capabilities)[providerId]).strategy, "unknown").toLowerCase();
  const rotateEvery = Math.max(1, finiteNumber(negativeMemoryPolicy.rotateExperimentAfterFailures, 1));
  const maxVariants = Math.max(1, finiteNumber(negativeMemoryPolicy.maxVariantsPerSignature, 5));
  const finalVariant = maxVariants - 1;
  const finalVariantGeneration = Math.max(1, finiteNumber(negativeMemoryPolicy.finalVariantGeneration, 1));
  const maxLearningGenerations = Math.max(
    finalVariantGeneration,
    finiteNumber(negativeMemoryPolicy.maxLearningGenerationsPerSignature, finalVariantGeneration),
  );
  // Generation/no-causal-exercise attempts may veto only the exact provider
  // and parent bytes that produced them. A sibling non-applicability result
  // is useful family context, not authority to ban a never-tried executor.
  const providerAttemptMemory = attemptMemory.filter((row) => (
    stringValue(row.providerId).toLowerCase() === providerId
    && memoryAppliesToParent(row, candidate)
  ));
  const providerCurrentMemory = negativeMemory.filter((row) => {
    if (stringValue(row.providerId).toLowerCase() !== providerId) return false;
    if (!memoryAppliesToParent(row, candidate)) return false;
    const consecutiveFailures = Math.max(0, finiteNumber(row.consecutiveFailures, 0));
    const failures = Math.max(0, finiteNumber(row.failures, 0));
    const successes = Math.max(0, finiteNumber(row.successes, 0));
    return consecutiveFailures > 0 || (successes === 0 && failures > 0);
  });
  const allMemoryMatches = providerCurrentMemory.filter((row) => {
    const failure = stringValue(row.failureClass);
    if (failure && failure !== evidence.failureClass) return false;
    const rowSignature = stringValue(row.signature);
    if (rowSignature && rowSignature !== signature) return false;
    // Historical success must not grant permanent immunity to a strategy that
    // is failing on current bytes. Accepted experiments reset
    // consecutiveFailures to zero; later bounded failures raise it again.
    // Legacy rows without that counter remain negative only when they never
    // recorded a success.
    const consecutiveFailures = Math.max(0, finiteNumber(row.consecutiveFailures, 0));
    const failures = Math.max(0, finiteNumber(row.failures, 0));
    const successes = Math.max(0, finiteNumber(row.successes, 0));
    return consecutiveFailures > 0 || (successes === 0 && failures > 0);
  });
  const currentFailureFamily = LLM_FAILURE_FAMILIES[canonicalFailureClass(evidence.failureClass)] ?? canonicalFailureClass(evidence.failureClass);
  const causalFamilyMemoryMatches = providerCurrentMemory.filter((row) => {
    const rowFailure = canonicalFailureClass(row.failureClass);
    const rowFamily = LLM_FAILURE_FAMILIES[rowFailure] ?? rowFailure;
    if (rowFailure && rowFamily !== currentFailureFamily) return false;
    const consecutiveFailures = Math.max(0, finiteNumber(row.consecutiveFailures, 0));
    const failures = Math.max(0, finiteNumber(row.failures, 0));
    const successes = Math.max(0, finiteNumber(row.successes, 0));
    return consecutiveFailures > 0 || (successes === 0 && failures > 0);
  });
  const finalProductionProfile = causalStrategyProfile(
    evidence.failureClass,
    finalVariant,
    finalVariantGeneration,
    finalVariant,
  );
  const productionMemoryMatches = allMemoryMatches.filter((row) => {
    const variant = Math.max(0, Math.min(finalVariant, finiteNumber(row.experimentVariant, 0)));
    if (variant !== finalVariant) return true;
    const generation = Math.max(1, finiteNumber(row.experimentGeneration, 1));
    if (generation !== finalVariantGeneration) return false;
    // Final causal strategies have their own memory identity. Historical
    // failures recorded under the generic adaptive profile must not pre-exhaust
    // a named strategy that has never actually run.
    if (finalProductionProfile) {
      return stringValue(row.profile) === finalProductionProfile;
    }
    return true;
  });
  const baseVariantStats = new Map();
  for (const row of allMemoryMatches) {
    const variant = Math.max(0, Math.min(finalVariant, finiteNumber(row.experimentVariant, 0)));
    if (variant === finalVariant) continue;
    const current = baseVariantStats.get(variant) ?? { failures: 0, consecutiveFailures: 0 };
    current.failures += Math.max(0, finiteNumber(row.failures, 0));
    current.consecutiveFailures = Math.max(current.consecutiveFailures, Math.max(0, finiteNumber(row.consecutiveFailures, 0)));
    baseVariantStats.set(variant, current);
  }
  let experimentVariant = 0;
  let experimentGeneration = 1;
  let experimentExhausted = false;
  if (learningMode) {
    const baseExhausted = Array.from({ length: finalVariant }, (_unused, variant) => variant)
      .every((variant) => {
        const stats = baseVariantStats.get(variant);
        return stats && stats.consecutiveFailures >= rotateEvery;
      });
    if (!baseExhausted) {
      for (let variant = 0; variant < finalVariant; variant += 1) {
        const stats = baseVariantStats.get(variant);
        if (!stats || stats.consecutiveFailures < rotateEvery) {
          experimentVariant = variant;
          break;
        }
      }
    } else {
      experimentVariant = finalVariant;
      const failedGenerations = new Set();
      for (const row of allMemoryMatches) {
        const variant = Math.max(0, Math.min(finalVariant, finiteNumber(row.experimentVariant, 0)));
        if (variant !== finalVariant) continue;
        const generation = Math.max(1, finiteNumber(row.experimentGeneration, 1));
        if (generation < finalVariantGeneration || generation > maxLearningGenerations) continue;
        const expectedProfile = causalStrategyProfile(
          evidence.failureClass,
          finalVariant,
          generation,
          finalVariant,
        );
        if (expectedProfile && stringValue(row.profile) !== expectedProfile) continue;
        if (Math.max(0, finiteNumber(row.consecutiveFailures, 0)) >= rotateEvery) {
          failedGenerations.add(generation);
        }
      }
      experimentGeneration = finalVariantGeneration;
      while (
        experimentGeneration <= maxLearningGenerations
        && failedGenerations.has(experimentGeneration)
      ) {
        experimentGeneration += 1;
      }
      if (experimentGeneration > maxLearningGenerations) {
        experimentGeneration = maxLearningGenerations;
        experimentExhausted = true;
      }
    }
  } else {
    const variantStats = new Map();
    for (const row of productionMemoryMatches) {
      const variant = Math.max(0, Math.min(finalVariant, finiteNumber(row.experimentVariant, 0)));
      const current = variantStats.get(variant) ?? { failures: 0, consecutiveFailures: 0 };
      current.failures += Math.max(0, finiteNumber(row.failures, 0));
      current.consecutiveFailures = Math.max(current.consecutiveFailures, Math.max(0, finiteNumber(row.consecutiveFailures, 0)));
      variantStats.set(variant, current);
    }
    experimentExhausted = Array.from({ length: maxVariants }, (_unused, variant) => variant)
      .every((variant) => {
        const stats = variantStats.get(variant);
        return stats && stats.consecutiveFailures >= rotateEvery;
      });
    if (!experimentExhausted) {
      for (let variant = 0; variant < maxVariants; variant += 1) {
        const stats = variantStats.get(variant);
        if (!stats || stats.consecutiveFailures < rotateEvery) {
          experimentVariant = variant;
          break;
        }
      }
    } else {
      experimentVariant = finalVariant;
    }
    experimentGeneration = experimentVariant === finalVariant ? finalVariantGeneration : 1;
  }
  const negativeMemoryMatches = allMemoryMatches.reduce((sum, row) => sum + Math.max(1, finiteNumber(row.failures, 0)), 0);
  const reusable = learnedSkills
    .filter((skill) => {
      const providers = stringArray(skill.providers ?? skill.provenOnProviders).map((value) => value.toLowerCase());
      const sameProviderPositiveProgram = skill.sameProviderPositiveProgram === true && providers.includes(providerId);
      const familyEligibleProviders = stringArray(skill.familyEligibleProviders).map((value) => value.toLowerCase());
      const familyStrategies = stringArray(skill.capabilityStrategies ?? skill.capabilityStrategy).map((value) => value.toLowerCase());
      if (skill.familyPriorOnly === true) {
        if (familyEligibleProviders.length && !familyEligibleProviders.includes(providerId)) return false;
        if (familyStrategies.length && capabilityStrategy && !familyStrategies.includes(capabilityStrategy)) return false;
      }
      // Strict same-provider positive programs are allowed to survive diagnostic
      // label drift. Family priors remain bounded to their causal cohort/strategy.
      return sameProviderPositiveProgram
        || !skill.failureClass
        || skill.failureClass === evidence.failureClass
        || skill.failure_class === evidence.failureClass;
    })
    .map((skill) => {
      const providers = stringArray(skill.providers ?? skill.provenOnProviders).map((value) => value.toLowerCase());
      const sameProviderPositiveProgram = skill.sameProviderPositiveProgram === true && providers.includes(providerId);
      const signatures = stringArray(skill.signatures ?? skill.evidenceSignatures);
      const strategies = stringArray(skill.capabilityStrategies ?? skill.capabilityStrategy).map((value) => value.toLowerCase());
      const stages = stringArray(skill.observedPipelineStages ?? skill.observedPipelineStage).map((value) => value.toLowerCase());
      const confidence = finiteNumber(skill.confidence, 0);
      const successCount = finiteNumber(skill.successCount, 0);
      const failureCount = finiteNumber(skill.failureCount, 0);
      const transferScore = learnedSkillTransferScore({
        skill,
        providerId,
        signature,
        capabilityStrategy,
        observedPipelineStage: stringValue(evidence.observedPipelineStage, "unknown"),
        providers,
        signatures,
        strategies,
        stages,
        confidence,
        successCount,
        failureCount,
        sameProviderPositiveProgram,
      });
      return {
        id: stringValue(skill.id),
        // planRepair performs a second failure-class filter. A strictly
        // validated same-provider program is intentionally failure-agnostic at
        // this point so it can be replayed after a diagnostic relabel.
        failureClass: sameProviderPositiveProgram ? null : (skill.failureClass ?? skill.failure_class ?? null),
        originalFailureClass: skill.failureClass ?? skill.failure_class ?? null,
        capabilities: stringArray(skill.capabilities),
        clientVersions: asRecord(skill.clientVersions ?? skill.runtimeVersions),
        actions: stringArray(skill.actions).length ? stringArray(skill.actions) : [`apply learned profile ${stringValue(skill.profile)}`],
        profile: stringValue(skill.profile) || null,
        learned: true,
        maturity: stringValue(skill.maturity, "experimental"),
        confidence,
        successCount,
        failureCount,
        providers,
        signatures,
        capabilityStrategies: strategies,
        observedPipelineStages: stages,
        transferScore,
        validated: skill.validated === true,
        sameProviderPositiveProgram,
        familyPriorOnly: skill.familyPriorOnly === true,
        familyEligibleProviders: stringArray(skill.familyEligibleProviders).map((value) => value.toLowerCase()),
        positiveProgramFingerprint: sameProviderPositiveProgram
          ? stringValue(asRecord(skill.positiveProgramFingerprintsByProvider)[providerId]).toLowerCase()
          : "",
        source: stringValue(skill.source),
      };
    })
    .filter((skill) => skill.id && skill.profile)
    .filter((skill) => (
      learningMode
      || skill.sameProviderPositiveProgram === true
      || learnedSkillTransferEligible(skill)
      || learnedSkillFamilyPriorEligible(skill, {
        capabilityStrategy,
        observedPipelineStage: stringValue(evidence.observedPipelineStage, "unknown"),
      })
    ))
    .sort((a, b) => b.transferScore - a.transferScore || b.confidence - a.confidence || b.successCount - a.successCount || a.id.localeCompare(b.id));

  const signatureCounts = asRecord(state.signatureCounts);
  const repeatedSignatureCount = finiteNumber(
    signatureCounts[signature],
    finiteNumber(state.repeatedSignatureCount, 0),
  );
  const explorationBudget = input.explorationChain === true
    ? asRecord(production.explorationChainBudget)
    : {};
  const plan = planRepair(evidence, {
    signature,
    learnedSkills: reusable,
    runtimeCompatibility,
    maxHypotheses: finiteNumber(production.maxHypotheses, 3),
    budget: {
      maxHypotheses: finiteNumber(production.maxHypotheses, 3),
      maxMutations: finiteNumber(explorationBudget.maxMutationsPerProvider, finiteNumber(production.maxMutationsPerProvider, 2)),
      maxRepeatedSignature: finiteNumber(explorationBudget.maxRepeatedSignature, finiteNumber(production.maxRepeatedSignature, 2)),
      maxGeneratedBytes: finiteNumber(explorationBudget.maxGeneratedBytesPerProvider, finiteNumber(production.maxGeneratedBytesPerProvider, 180000)),
      maxElapsedMs: finiteNumber(explorationBudget.maxElapsedMsPerProvider, finiteNumber(production.maxElapsedMsPerProvider, 45000)),
      mutationCount: finiteNumber(state.mutationCount, 0),
      repeatedSignatureCount,
      generatedBytes: finiteNumber(state.generatedBytes, 0),
      elapsedMs: finiteNumber(state.elapsedMs, 0),
    },
    learningLab: stringValue(input.mode) === "learning",
    coreMutationRequested: state.coreMutationRequested === true,
  });
  const hypotheses = asArray(plan.hypotheses).filter(isRecord);
  const baseRepairTarget = resolveRepairTarget(plan.failureClass, capabilityStrategy, evidence.observedPipelineStage, stringValue(input.mode, "quick"));
  const positiveProgramReplayHint = experimentExhausted
    ? providerPositiveProgramReplayHint(reusable, allMemoryMatches, rotateEvery)
    : { profile: "", method: "", index: -1, positiveProgramFingerprint: "" };
  const structuralEvidence = asRecord(candidate.structuralRepairEvidence);
  const exactHtmlTokenSource = (
    structuralEvidence.profile === "html_class_token_exact_v1"
    && structuralEvidence.source === "current_candidate_bytes"
    && structuralEvidence.diagnosticOnly === true
    && structuralEvidence.proofAuthority === false
    && /^[0-9a-f]{64}$/.test(stringValue(structuralEvidence.sourceSha256))
  );
  const sourceEligibility = {
    exactHtmlTokenSource,
    structuredSearchResponseBinding: structuredSearchTransitionGapEligible,
  };
  // Cross-origin script observations have no provider-owned script authority.
  // Try ONE existing safe, provider-owned document request miner rather than
  // repeatedly using generic traversal or blindly downloading foreign JS.
  const sourcePlayerFrontierCandidate = sourcePlayerFrontierHypothesisReady
    ? postExhaustionStrategyHint(
        "media_extraction_gap", negativeMemory.filter((row) => (
          stringValue(row.providerId).toLowerCase() === providerId
          && memoryAppliesToParent(row, candidate)
        )), rotateEvery, "document_request_contract_mining_v2",
        sourceEligibility, attemptMemory.filter((row) => (
          stringValue(row.providerId).toLowerCase() === providerId
          && memoryAppliesToParent(row, candidate)
        )),
      )
    : { profile: "", method: "", index: -1 };
  const sourcePlayerFrontierHint = sourcePlayerFrontierCandidate.profile === "document_request_contract_mining_v2"
    ? sourcePlayerFrontierCandidate : { profile: "", method: "", index: -1 };
  const postExhaustionCandidateProfiles = postExhaustionCandidates(evidence.failureClass)
    .map((row) => stringValue(row.profile))
    .filter((profile) => profile && (profile !== "html_class_token_exact_v1" || exactHtmlTokenSource));
  // An architecture FORCE promotion is followed by ONE representative replay.
  // That replay must execute the newly materialized profile even when older
  // base variants have not yet exhausted: otherwise the run measures a base
  // profile and falsely appears to validate (or reject) the new architecture.
  // Ordinary production and Learning preserve their previous rotation policy.
  const forcePreferredProfile = stringValue(input.forcePreferredStrategy).toLowerCase();
  // This is an inert, source-child-pinned observation emitted by the common
  // Brain after a generated/explored HTML player. It only prioritizes ONE
  // installed sandbox strategy; it cannot grant production/publication proof.
  const crossWave = asRecord(candidate.crossWaveCausalSuccessor);
  const crossWaveCausalReady = (
    explorationMode && !learningMode
    && stringValue(candidate.parentAuthority).toLowerCase() === "sandbox-cross-wave-nonpublishable"
    && crossWave.profile === "external_player_script_request_bootstrap_v1"
    && crossWave.failureClass === "media_extraction_gap"
    && /^[a-z][a-z0-9_]{0,95}$/.test(stringValue(crossWave.sourceProfile))
    && /^[0-9a-f]{64}$/.test(stringValue(candidate.parentArtifactSha256))
    && crossWave.sourceChildSha256 === candidate.parentArtifactSha256
    && Number.isInteger(crossWave.sourceRound) && crossWave.sourceRound > 0
    && crossWave.deepestStage === "player"
    && crossWave.identitySafe === true
    && crossWave.proofAuthority === false
    && crossWave.publicationAuthority === false
    && Number.isInteger(crossWave.successfulPlayerResponseCount)
    && crossWave.successfulPlayerResponseCount > 0
    && Number.isInteger(crossWave.playerScriptResourceCount)
    && crossWave.playerScriptResourceCount > 0
    && Number.isInteger(crossWave.playerScriptResourceDelta)
    && crossWave.playerScriptResourceDelta > 0
    && crossWave.playerScriptResourceDelta <= crossWave.playerScriptResourceCount
    && crossWave.externalScriptBootstrapRequestCount === 0
  );
  const learningPreferredProfile = learningMode
    ? stringValue(input.learningPreferredStrategy).toLowerCase()
    : "";
  const learningSourceEligibility = learningPreferredProfile === "external_player_script_request_bootstrap_v1"
    ? { ...sourceEligibility, blockUnfetchedScriptContinuation: true }
    : sourceEligibility;
  const rawLearningPreferredFailureClass = learningMode
    ? stringValue(input.learningPreferredFailureClass).toLowerCase()
    : "";
  const learningPreferredFailureClass = rawLearningPreferredFailureClass
    ? canonicalFailureClass(rawLearningPreferredFailureClass)
    : "";
  const learningPreferredCandidateProfiles = learningPreferredFailureClass
    ? postExhaustionCandidates(learningPreferredFailureClass)
        .map((row) => stringValue(row.profile))
        .filter(Boolean)
    : [];
  // Canonical census may still report search_gap while exact current-parent
  // Learning has already reached an identity-safe HTML player containing an
  // owned external script. A one-shot explicit FORCE of the installed external
  // script executor must use THAT observed causal frontier, not rerun search.
  // This is scheduling evidence only, NEVER playback/mutation authority.
  const forcePlayerScriptCausalBridge = (
    explorationMode && !learningMode
    && forcePreferredProfile === "external_player_script_request_bootstrap_v1"
    && canonicalFailureClass(evidence.failureClass) !== "media_extraction_gap"
    && /^[0-9a-f]{64}$/.test(stringValue(candidate.parentArtifactSha256).toLowerCase())
    && providerCurrentMemory.some((memory) => {
      const summary = asRecord(memory.networkExecutionSummary);
      const execution = asRecord(memory.lastExecutionEvidence);
      return memory.executionObserved === true
        && memory.causalExerciseObserved !== false
        && /^[0-9a-f]{64}$/.test(stringValue(memory.parentArtifactSha256).toLowerCase())
        && stringValue(memory.parentArtifactSha256).toLowerCase()
          === stringValue(candidate.parentArtifactSha256).toLowerCase()
        && /^\d{4}-\d{2}-\d{2}T/.test(stringValue(memory.lastObservedAt))
        && stringValue(summary.deepestStage).toLowerCase() === "player"
        && finiteNumber(summary.successfulPlayerResponseCount, 0) > 0
        && finiteNumber(summary.playerScriptResourceCount, 0) > 0
        && stringArray(summary.playerScriptResourceOrigins).includes("same_origin")
        && stringArray(summary.playerScriptResourceLocations)
          .some((location) => ["src_attribute", "inline_import"].includes(location))
        && Number.isFinite(Number(execution.identityContradictionsAfter))
        && finiteNumber(execution.identityContradictionsAfter, 0)
          <= finiteNumber(execution.identityContradictionsBefore, 0);
    })
  );
  // The distinct response-continuation executor requires real *previous*
  // external-script player HTML, not a census classification or a FORCE label.
  // The reports are bound to current parent bytes, generated child bytes, and
  // a matching sandbox-only causal progression. Exact implementation negative
  // memory is still enforced by postExhaustionStrategyHint below.
  const forcePlayerResponseContinuationAttestation = (
    explorationMode && !learningMode
    && forcePreferredProfile === "player_response_continuation_v1"
  )
    ? playerResponseContinuationHistoricalAttestation(
        providerId, candidate.parentArtifactSha256,
      )
    : { attested: false, scope: "" };
  const forcePlayerResponseContinuationBridge = Boolean(
    forcePlayerResponseContinuationAttestation.attested
    && (
      forcePlayerResponseContinuationAttestation.scope === "exact-parent"
      || (
        forcePlayerResponseContinuationAttestation.scope === "same-provider-rematerialized"
        && stringValue(candidate.parentAuthority).toLowerCase()
          === "published-exact-current-bytes"
      )
    )
  );
  const forcePlayerResponseContinuationBridgeScope = forcePlayerResponseContinuationBridge
    ? stringValue(forcePlayerResponseContinuationAttestation.scope)
    : "";
  // Cross-parent attestation authorizes only one sandbox experiment on exact
  // current published bytes. It does not assert that the old player frontier
  // survived rematerialization; the replay itself must prove that.
  const forcePreferredProvenanceReady = (
    forcePreferredProfile !== "player_response_continuation_v1"
    || forcePlayerResponseContinuationBridge
  );
  const forcePreferredMediaBridge = (
    forcePlayerScriptCausalBridge || forcePlayerResponseContinuationBridge
  );
  const forcePreferredCausalFailureClass = forcePreferredMediaBridge
    ? "media_extraction_gap" : evidence.failureClass;
  const forcePreferredCandidateProfiles = postExhaustionCandidates(forcePreferredCausalFailureClass)
    .map((row) => stringValue(row.profile))
    .filter(Boolean);
  const forcePreferredEligible = (
    explorationMode && !learningMode
    && forcePreferredProvenanceReady
    && (!experimentExhausted || forcePreferredMediaBridge)
    && Boolean(forcePreferredProfile)
    && forcePreferredCandidateProfiles.includes(forcePreferredProfile)
  );
  const earlyForceHint = forcePreferredEligible
    ? postExhaustionStrategyHint(
        forcePreferredCausalFailureClass,
        forcePreferredMediaBridge ? providerCurrentMemory : causalFamilyMemoryMatches,
        rotateEvery, forcePreferredProfile, sourceEligibility, providerAttemptMemory,
      )
    : { profile: "", method: "", index: -1 };
  // Exact-source preferred Learning handoffs remain eligible after base
  // generations exhaust. postExhaustionStrategyHint still checks the current
  // implementation fingerprint and negative memory: exhausted *base* profiles
  // must not suppress a never-executed causally distinct successor.
  const crossWaveCausalHint = (
    crossWaveCausalReady && !forcePreferredProfile
  )
    ? postExhaustionStrategyHint(
        // The successor's identity is the exact current child+implementation.
        // Old search/route failures must not hide a prior *media* failure of
        // this same executable script profile on those bytes.
        "media_extraction_gap", providerCurrentMemory,
        rotateEvery, crossWave.profile, sourceEligibility, providerAttemptMemory,
      )
    : { profile: "", method: "", index: -1 };
  // A fallback is not the selected *requested* script executor. Preserve
  // fallback scheduling separately, without granting its parent script-specific
  // provenance to a different candidate implementation.
  const crossWaveCausalStrategyCandidate = Boolean(crossWaveCausalHint.profile);

  const learningPreferredEligible = (
    learningMode
    && Boolean(learningPreferredProfile)
    && Boolean(learningPreferredFailureClass)
    && learningPreferredCandidateProfiles.includes(learningPreferredProfile)
  );
  const earlyLearningHint = learningPreferredEligible
    ? postExhaustionStrategyHint(
        // Learning has an explicit causal failure context. Filter negatives
        // by exact provider/parent/profile, not the old census failure family.
        learningPreferredFailureClass, providerCurrentMemory, rotateEvery,
        learningPreferredProfile, learningSourceEligibility, providerAttemptMemory,
      )
    : { profile: "", method: "", index: -1 };
  const learningPreferredSelectedEarly = (
    learningPreferredEligible && earlyLearningHint.profile === learningPreferredProfile
  );
  const learningPreferredFallbackSelectedEarly = Boolean(
    learningPreferredEligible
    && earlyLearningHint.profile
    && earlyLearningHint.profile !== learningPreferredProfile
  );
  const learningPreferredStrategySelectedEarly = Boolean(
    learningPreferredSelectedEarly || learningPreferredFallbackSelectedEarly
  );
  // The preferred executor is one-shot authority, not a permanent lock. Once
  // exact provider/parent negative memory proves that implementation failed,
  // postExhaustionStrategyHint() may return the next causally eligible sibling.
  // Preserve that sibling immediately instead of wasting base variants before
  // reaching the same fallback at final-generation exhaustion.
  const forcePreferredSelectedEarly = (
    forcePreferredEligible && earlyForceHint.profile === forcePreferredProfile
  );
  // A structured JSON search contract without any known terminal request/value
  // program is already a causal diagnosis. First bind response values to the
  // next route/id, then infer the terminal request program. Only after both
  // exact implementations are executed-negative does the LLM regain ownership.
  const structuredSearchBindingProfile = structuredSearchTransitionGapEligible
    ? "search_response_route_binding_v1"
    : "";
  const structuredSearchBindingHint = (
    explorationMode
    && experimentExhausted
    && !positiveProgramReplayHint.profile
    && !forcePreferredProfile
    && !learningPreferredProfile
    && Boolean(structuredSearchBindingProfile)
  )
    ? postExhaustionStrategyHint(
        evidence.failureClass,
        causalFamilyMemoryMatches,
        rotateEvery,
        structuredSearchBindingProfile,
        sourceEligibility,
        providerAttemptMemory,
      )
    : { profile: "", method: "", index: -1 };
  const structuredSearchBindingSelected = Boolean(
    structuredSearchBindingProfile
    && structuredSearchBindingHint.profile === structuredSearchBindingProfile
  );
  const structuredRequestProgramProfile = (
    structuredSearchTransitionGapEligible && !structuredSearchBindingSelected
  )
    ? "terminal_request_program_inference_v1"
    : "";
  const structuredRequestProgramHint = (
    explorationMode
    && experimentExhausted
    && !positiveProgramReplayHint.profile
    && !forcePreferredProfile
    && !learningPreferredProfile
    && Boolean(structuredRequestProgramProfile)
  )
    ? postExhaustionStrategyHint(
        evidence.failureClass,
        causalFamilyMemoryMatches,
        rotateEvery,
        structuredRequestProgramProfile,
        sourceEligibility,
        providerAttemptMemory,
      )
    : { profile: "", method: "", index: -1 };
  const structuredRequestProgramSelected = Boolean(
    structuredRequestProgramProfile
    && structuredRequestProgramHint.profile === structuredRequestProgramProfile
  );
  const structuredExperiencePreferredProfile = structuredSearchBindingSelected
    ? structuredSearchBindingProfile
    : structuredRequestProgramSelected
      ? structuredRequestProgramProfile
      : "";
  const structuredExperienceHint = structuredSearchBindingSelected
    ? structuredSearchBindingHint
    : structuredRequestProgramSelected
      ? structuredRequestProgramHint
      : { profile: "", method: "", index: -1 };
  const structuredExperiencePreferredSelected = Boolean(structuredExperiencePreferredProfile);
  // A fresh fingerprinted advisor experiment is executable Brain output, not
  // decoration. After base exhaustion it must get one bounded attempt before
  // a generic coded post-exhaustion strategy. Otherwise Qwen can be called
  // successfully while another executor actually runs, losing causal
  // attribution and poisoning the learning loop. Strict same-provider positive
  // replay and an explicit architecture-FORCE preferred profile remain stronger
  // authorities.
  const immediateRequestAmplificationStall = (
    // Fast Repair and Learning both execute sandbox-only candidates behind the
    // same playable/publication gates. Exact executed evidence that a strategy
    // only amplifies requests is therefore strong enough to change the NEXT
    // hypothesis in either lane; it never grants acceptance authority.
    explorationMode
    && !experimentExhausted
    && !forcePreferredProfile
    && !learningPreferredProfile
    && ["route_proven_gap", "search_gap", "media_extraction_gap", "content_identity_gap"].includes(canonicalFailureClass(evidence.failureClass))
    && causalFamilyMemoryMatches.some((memory) => (
      memory.executionObserved === true
      && experimentExplorationReason(memory)
        === "exploration_request_amplification_without_frontier"
    ))
  );
  // A real, executed negative of the generic fallback with no causal gain
  // is a reason to change METHOD, not to burn four more variants of the same
  // fallback. The prior is exact-provider/parent/failure-family bound above.
  // Never infer an executable provider mutation from WAF/transport failures,
  // unexecuted profiles, a sibling's negative memory, or a stale byte SHA.
  const immediateGenericNoGainStall = (
    explorationMode
    && !experimentExhausted
    && !forcePreferredProfile
    && !learningPreferredProfile
    && ["route_proven_gap", "search_gap", "media_extraction_gap", "content_identity_gap"].includes(canonicalFailureClass(evidence.failureClass))
    && causalFamilyMemoryMatches.some((memory) => (
      memory.executionObserved === true
      && stringValue(memory.profile).toLowerCase() === "adaptive_runtime_recovery"
      && Math.max(0, finiteNumber(memory.consecutiveFailures, 0)) >= rotateEvery
      && experimentExplorationReason(memory) === "exploration_no_causal_evidence_gain"
    ))
  );
  const immediateCausalMethodHint = (
    immediateRequestAmplificationStall || immediateGenericNoGainStall
  )
    ? postExhaustionStrategyHint(
        evidence.failureClass,
        causalFamilyMemoryMatches,
        rotateEvery,
        "",
        sourceEligibility,
        providerAttemptMemory,
      )
    : { profile: "", method: "", index: -1 };

  const executionOutcomePreferredProfile = executionOutcomeFailureApplied
    ? "identity_alias_search_traversal_v1"
    : "";
  const executionOutcomeHint = (
    executionOutcomePreferredProfile
    && postExhaustionCandidateProfiles.includes(executionOutcomePreferredProfile)
  )
    ? postExhaustionStrategyHint(
        evidence.failureClass,
        providerCurrentMemory,
        rotateEvery,
        executionOutcomePreferredProfile,
        sourceEligibility,
        providerAttemptMemory,
      )
    : { profile: "", method: "", index: -1 };
  const executionOutcomeStrategySelected = Boolean(executionOutcomeHint.profile);
  const executionOutcomePreferredSelected = Boolean(
    executionOutcomePreferredProfile
    && executionOutcomeHint.profile === executionOutcomePreferredProfile
  );

  const preEscalationLlmAdvisorHint = (
    explorationMode
    && experimentExhausted
    && !positiveProgramReplayHint.profile
    && !forcePreferredProfile
    && !learningPreferredProfile
    && !structuredExperiencePreferredSelected
  )
    ? llmAdvisorStrategyHint(
        providerId,
        evidence.failureClass,
        causalFamilyMemoryMatches,
        rotateEvery,
        true,
      )
    : { profile: "", strategy: "", confidence: 0, experiment: {}, experimentFingerprint: "", guidanceKind: "" };
  const preEscalationLlmExecutable = Boolean(
    preEscalationLlmAdvisorHint.profile
    && /^[0-9a-f]{64}$/.test(
      stringValue(preEscalationLlmAdvisorHint.experimentFingerprint).toLowerCase(),
    )
  );
  const postExhaustionHint = positiveProgramReplayHint.profile
    ? positiveProgramReplayHint
    : executionOutcomeStrategySelected
      ? executionOutcomeHint
      : structuredExperiencePreferredSelected
      ? structuredExperienceHint
      : forcePreferredSelectedEarly
        ? earlyForceHint
        : crossWaveCausalStrategyCandidate
          ? crossWaveCausalHint
        : learningPreferredStrategySelectedEarly
          ? earlyLearningHint
          : sourcePlayerFrontierHint.profile
            ? sourcePlayerFrontierHint
          : immediateCausalMethodHint.profile
            ? immediateCausalMethodHint
            : (explorationMode && experimentExhausted && !preEscalationLlmExecutable
               && forcePreferredProvenanceReady)
              ? postExhaustionStrategyHint(
                  learningPreferredProfile ? learningPreferredFailureClass : evidence.failureClass,
                  learningPreferredProfile ? providerCurrentMemory : causalFamilyMemoryMatches,
                  rotateEvery,
                  forcePreferredProfile || learningPreferredProfile,
                  learningPreferredProfile ? learningSourceEligibility : sourceEligibility,
                  providerAttemptMemory,
                )
              : { profile: "", method: "", index: -1 };
  // Only the final winning profile has execution provenance. A blocked
  // external-script implementation may rotate to document mining; calling
  // that fallback the external-script successor corrupts attribution.
  const crossWaveCausalSelected = Boolean(
    crossWaveCausalReady
    && postExhaustionHint.profile === crossWave.profile
  );
  const crossWaveCausalFallbackSelected = Boolean(
    crossWaveCausalReady
    && crossWaveCausalHint.profile
    && crossWaveCausalHint.profile !== crossWave.profile
    && postExhaustionHint.profile === crossWaveCausalHint.profile
  );
  // The requested executor can also be selected AFTER base exhaustion.
  // Record the exact final selection, not just the pre-exhaustion branch.
  const forcePreferredSelected = Boolean(
    explorationMode && !learningMode && forcePreferredProfile
    && forcePreferredProvenanceReady
    && postExhaustionHint.profile === forcePreferredProfile
  );
  const learningPreferredSelected = Boolean(
    learningMode && learningPreferredProfile
    && learningPreferredFailureClass
    && postExhaustionHint.profile === learningPreferredProfile
  );
  const strategyEscalated = Boolean(postExhaustionHint.profile);
  const architectureGapEscalation = (
    explorationMode
    && (
      stringValue(baseRepairTarget.repairType) === "architecture_gap"
      || canonicalFailureClass(evidence.failureClass) === "unknown_failure"
    )
  );
  const metaGapAdvisorHint = preEscalationLlmExecutable
    ? preEscalationLlmAdvisorHint
    : (
        explorationMode
        && (experimentExhausted || architectureGapEscalation)
        && !strategyEscalated
      )
      ? llmAdvisorStrategyHint(
          providerId,
          evidence.failureClass,
          causalFamilyMemoryMatches,
          rotateEvery,
          true,
        )
      : { profile: "", strategy: "", confidence: 0, experiment: {}, experimentFingerprint: "", guidanceKind: "" };
  const metaGapEscalated = (
    Boolean(metaGapAdvisorHint.profile)
    && stringValue(metaGapAdvisorHint.guidanceKind).toLowerCase() === "meta-gap-synthesis"
  );
  const providerPositiveProgramProductionRescue = (
    !explorationMode
    && experimentExhausted
    && postExhaustionHint.profile === "provider_positive_program_replay_v1"
    && /^[0-9a-f]{64}$/.test(stringValue(postExhaustionHint.positiveProgramFingerprint).toLowerCase())
  );
  const repairTarget = (
    experimentExhausted
    || strategyEscalated
    || metaGapEscalated
    || forcePreferredSelected
    || learningPreferredSelected
  )
    ? (
        (strategyEscalated || metaGapEscalated)
          ? (
              providerPositiveProgramProductionRescue
                ? {
                    ...baseRepairTarget,
                    profiles: [postExhaustionHint.profile],
                    learningDisposition: "replay_strict_same_provider_positive_program",
                  }
                : {
                    ...baseRepairTarget,
                    scope: "learning",
                    repairType: metaGapEscalated ? "synthesized_strategy" : "evolved_strategy",
                    engine: "brain_learning_lab",
                    pipelineStage: "learning",
                    profiles: [metaGapEscalated ? metaGapAdvisorHint.profile : postExhaustionHint.profile],
                    learningDisposition: metaGapEscalated
                      ? "execute_meta_gap_synthesized_strategy"
                      : "execute_bounded_evolved_strategy",
                  }
            )
          : explorationMode
            ? {
                ...baseRepairTarget,
                scope: "learning",
                repairType: "architecture_gap",
                engine: "brain_learning_lab",
                pipelineStage: "learning",
                profiles: [],
                learningDisposition: "propose_new_or_evolved_core_type",
              }
            : {
                ...baseRepairTarget,
                scope: "deferred",
                repairType: "experiment_strategy_exhausted",
                engine: "independent_learning_queue",
                pipelineStage: "deferred_learning",
                profiles: [],
                learningDisposition: "queue_new_strategy_after_variant_exhaustion",
              }
      )
    : baseRepairTarget;
  // A strict same-provider positive program is stronger evidence than an
  // advisory hypothesis. Once selected as the production rescue, it owns the
  // bounded attempt and the LLM advisor must not re-open a mixed execution set.
  const candidateLlmAdvisorHint = preEscalationLlmExecutable
    ? preEscalationLlmAdvisorHint
    : metaGapEscalated
      ? metaGapAdvisorHint
      : (
          !providerPositiveProgramProductionRescue
          // Before base exhaustion the advisor remains ordinary hypothesis
          // ordering. After exhaustion, the pre-escalation selector above owns
          // any fresh fingerprinted experiment; only its absence allows a coded
          // post-exhaustion executor to take control.
          && (!experimentExhausted || !learningMode || !strategyEscalated)
        )
        ? llmAdvisorStrategyHint(
            providerId,
            evidence.failureClass,
            causalFamilyMemoryMatches,
            rotateEvery,
            experimentExhausted,
          )
        : { profile: "", strategy: "", confidence: 0, experiment: {}, experimentFingerprint: "", guidanceKind: "" };
  const llmAdvisorHint = (
    learningMode && experimentExhausted
    && !/^[0-9a-f]{64}$/.test(stringValue(candidateLlmAdvisorHint.experimentFingerprint).toLowerCase())
  )
    ? { profile: "", strategy: "", confidence: 0, experiment: {}, experimentFingerprint: "", guidanceKind: "" }
    : candidateLlmAdvisorHint;
  // After Learning exhaustion, a profile label alone is not a new experiment.
  // Only a fingerprinted hypothesis can reopen the exhausted Learning lane.
  const learningAdvisorExperimentNovel = (
    !learningMode || !experimentExhausted
    || /^[0-9a-f]{64}$/.test(stringValue(llmAdvisorHint.experimentFingerprint).toLowerCase())
  );
  const llmAdvisorProductionRescue = (
    !explorationMode
    && experimentExhausted
    && Boolean(llmAdvisorHint.profile)
  );
  const llmAdvisorExplorationRescue = (
    explorationMode
    && experimentExhausted
    && Boolean(llmAdvisorHint.profile)
    && learningAdvisorExperimentNovel
    && !strategyEscalated
    && !metaGapEscalated
  );
  const historicalHint = (
    !experimentExhausted
    && learningMode
    && experimentVariant >= Math.max(1, finalVariant - 1)
  )
    ? historicalStrategyHint(
        providerId,
        evidence.failureClass,
        experimentGeneration,
        allMemoryMatches,
        rotateEvery,
      )
    : { profile: "", caseId: "", solutionClass: "" };
  const effectiveRepairTarget = llmAdvisorProductionRescue
    ? baseRepairTarget
    : llmAdvisorExplorationRescue
      ? {
          ...baseRepairTarget,
          scope: "learning",
          repairType: "synthesized_strategy",
          engine: "brain_learning_lab",
          pipelineStage: "learning",
          profiles: [llmAdvisorHint.profile],
          learningDisposition: "execute_learning_advisor_strategy",
        }
      : repairTarget;
  // A fresh, same-execution provider HTTP route changes the FIRST bounded
  // executable hypothesis, not merely a display-only failure label. Historic
  // audit-44 batches selected adaptive_runtime_recovery for every profile,
  // even when Fast had already fetched player/detail sources successfully.
  // This route is NOT content/media proof and never bypasses deep/native gates.
  const sourceObserved = asRecord(result.sourceProofFrontier);
  const fastSourceBound = (
    sourceObserved.sameRun === true
    && sourceObserved.providerResponseObserved === true
    && sourceObserved.publicationAuthority === false
    && sourceObserved.identityVerified === false
    && sourceObserved.mediaVerified === false
  );
  // Deep's own provider-origin 2xx observations belong to the currently
  // staged source bytes. They are strategy priors, never proof of playback,
  // identity, season/episode, or publication.
  const deepSourceCounts = {};
  const deepRoleAliases = {
    catalogue: "search", content_lookup: "detail", season: "episode",
    embed: "player",
  };
  const supportedDeepRoles = new Set([
    "search", "detail", "episode", "player", "source", "api",
  ]);
  for (const test of asArray(result.tests).filter(isRecord).slice(0, 12)) {
    for (const observation of asArray(test.network_observations).filter(isRecord).slice(0, 96)) {
      const httpCode = observation.status;
      if (
        observation.infrastructure === true
        || observation.ok !== true
        || observation.source_challenge === true
        || typeof httpCode !== "number" || !Number.isInteger(httpCode)
        || httpCode < 200 || httpCode >= 300
      ) continue;
      const rawRole = stringValue(observation.stage).trim().toLowerCase();
      const role = deepRoleAliases[rawRole] || rawRole;
      if (!supportedDeepRoles.has(role)) continue;
      deepSourceCounts[role] = Math.min(512, (deepSourceCounts[role] || 0) + 1);
    }
  }
  const fastRouteCounts = fastSourceBound ? asRecord(sourceObserved.roleCounts) : {};
  const sourceRouteCounts = { ...deepSourceCounts, ...fastRouteCounts };
  const deepSourceBound = Object.keys(deepSourceCounts).length > 0;
  const sourceFrontierOrigin = fastSourceBound ? "fast-current-run" : deepSourceBound
    ? "deep-current-staged-bytes" : "";
  const directSourceProfile = (
    (fastSourceBound || deepSourceBound)
    && explorationMode && !learningMode
    && !experimentExhausted
    && !forcePreferredProfile
    && !learningPreferredProfile
    && stringValue(plan.action) === "probe-targeted-repair"
    && baseRepairTarget.scope === "capability"
  )
    ? canonicalFailureClass(evidence.failureClass) === "media_extraction_gap"
      && finiteNumber(sourceRouteCounts.player, 0) > 0
      ? "player_media_extractor_v1"
      : canonicalFailureClass(evidence.failureClass) === "player_gap"
        && (finiteNumber(sourceRouteCounts.detail, 0) > 0
          || finiteNumber(sourceRouteCounts.source, 0) > 0
          || finiteNumber(sourceRouteCounts.embed, 0) > 0
          || finiteNumber(sourceRouteCounts.api, 0) > 0
          || finiteNumber(sourceRouteCounts.episode, 0) > 0)
        ? "proven_route_terminal_traversal_v1"
        : canonicalFailureClass(evidence.failureClass) === "search_gap"
          && finiteNumber(sourceRouteCounts.search, 0) > 0
          ? "search_contract_inference_v1"
          : canonicalFailureClass(evidence.failureClass) === "chain_terminal_gap"
            && (finiteNumber(sourceRouteCounts.detail, 0) > 0
              || finiteNumber(sourceRouteCounts.player, 0) > 0
              || finiteNumber(sourceRouteCounts.source, 0) > 0
              || finiteNumber(sourceRouteCounts.episode, 0) > 0
              || finiteNumber(sourceRouteCounts.api, 0) > 0)
            ? "chain_terminal_extractor_v1"
            : canonicalFailureClass(evidence.failureClass) === "variant_coverage_gap"
              && finiteNumber(sourceRouteCounts.player, 0) > 0
              ? "player_protocol_family_replay_v1"
              : canonicalFailureClass(evidence.failureClass) === "playback_context_gap"
                && (finiteNumber(sourceRouteCounts.player, 0) > 0
                  || finiteNumber(sourceRouteCounts.source, 0) > 0)
                ? "player_response_continuation_v1"
                : ""
    : "";
  const firstSourceProfile = directSourceProfile && !negativeMemory.some((row) => (
    stringValue(row.providerId).toLowerCase() === providerId
    && stringValue(row.profile).toLowerCase() === directSourceProfile
    && memoryAppliesToParent(row, candidate)
    && row.executionObserved === true
    && row.causalExerciseObserved !== false
  )) ? directSourceProfile : "";
  const causalProfile = strategyEscalated
    ? postExhaustionHint.profile
    : (
        llmAdvisorHint.profile
        || (
          experimentExhausted
            ? ""
            : (
                firstSourceProfile
                || historicalHint.profile
                || causalStrategyProfile(
                  evidence.failureClass,
                  experimentVariant,
                  experimentGeneration,
                  finalVariant,
                )
              )
        )
      );
  const executionRepairTarget = causalProfile
    ? {
        ...effectiveRepairTarget,
        profiles: [
          causalProfile,
          ...stringArray(effectiveRepairTarget.profiles).filter((profile) => profile !== "adaptive_runtime_recovery" && profile !== causalProfile),
        ],
      }
    : effectiveRepairTarget;
  const effectiveAction = (
    strategyEscalated
    || metaGapEscalated
    || llmAdvisorProductionRescue
    || llmAdvisorExplorationRescue
  )
    ? "probe-targeted-repair"
    : experimentExhausted
      ? (explorationMode ? "collect-more-evidence" : "deferred_retry")
      : stringValue(plan.action, "deferred_retry");
  const effectiveExitReason = (
    strategyEscalated
    || metaGapEscalated
    || llmAdvisorProductionRescue
    || llmAdvisorExplorationRescue
  )
    ? null
    : experimentExhausted
      ? (explorationMode ? "learning_generations_exhausted" : "experiment_variants_exhausted")
      : plan.exitReason ?? null;
  const effectiveHypotheses = (
    experimentExhausted
    && !strategyEscalated
    && !metaGapEscalated
    && !llmAdvisorProductionRescue
    && !llmAdvisorExplorationRescue
  ) ? [] : hypotheses;
  let allowedProfiles = profilesForRepairTarget(
    { ...plan, action: effectiveAction, hypotheses: effectiveHypotheses },
    executionRepairTarget,
  );
  // A fresh source-first causal choice must reach the FIRST executable
  // profile, not be displaced by a historical transferred hypothesis.
  if (firstSourceProfile && allowedProfiles.includes(firstSourceProfile)) {
    allowedProfiles = [firstSourceProfile, ...allowedProfiles.filter(
      (profile) => profile !== firstSourceProfile,
    )];
  }
  const staticProfile = "html_class_token_exact_v1";
  const staticFingerprint = strategyImplementationFingerprint(staticProfile);
  // A real source-byte signature may prioritize a known generic parser Lego.
  // It cannot bypass an exhausted/deferred/identity-protection plan, explicit
  // FORCE strategy, or a failed same-implementation negative-memory replay.
  const structurallyEligible = (
    effectiveAction === "probe-targeted-repair"
    && executionRepairTarget.scope === "capability"
    && allowedProfiles.length > 0
    && !forcePreferredProfile
    && !learningPreferredProfile
    && structuralEvidence.profile === staticProfile
    && structuralEvidence.source === "current_candidate_bytes"
    && structuralEvidence.diagnosticOnly === true
    && structuralEvidence.proofAuthority === false
    && /^[0-9a-f]{64}$/.test(stringValue(structuralEvidence.sourceSha256))
    && ["route_proven_gap", "search_gap"].includes(canonicalFailureClass(evidence.failureClass))
  );
  const structuralAlreadyFailed = structurallyEligible && negativeMemory.some((row) => (
    stringValue(row.providerId).toLowerCase() === providerId
    && memoryAppliesToParent(row, candidate)
    && stringValue(row.profile).toLowerCase() === staticProfile
    && row.executionObserved === true
    && (
      finiteNumber(row.consecutiveFailures, 0) > 0
      || (finiteNumber(row.failures, 0) > 0 && finiteNumber(row.successes, 0) === 0)
    )
    && (
      !stringValue(row.strategyImplementationFingerprint)
      || stringValue(row.strategyImplementationFingerprint).toLowerCase() === staticFingerprint
    )
  ));
  const sourceStructuralProfileSelected = structurallyEligible && !structuralAlreadyFailed;
  if (sourceStructuralProfileSelected) {
    allowedProfiles = [staticProfile, ...allowedProfiles.filter((profile) => profile !== staticProfile)];
  }
  return {
    brainVersion: finiteNumber(plan.brainVersion, BRAIN_CONTROL_PLANE_VERSION),
    providerId,
    parentArtifactSha256: stringValue(candidate.parentArtifactSha256).toLowerCase(),
    parentAuthority: stringValue(candidate.parentAuthority).toLowerCase(),
    failureClass: stringValue(plan.failureClass, "unknown_failure"),
    derivedFailureClass,
    executionOutcomeFailureApplied,
    executionOutcomeFailureClass: executionOutcomeFailureApplied ? "content_identity_gap" : "",
    executionOutcomeSourceProfile: executionOutcomeFrontier.applied ? executionOutcomeFrontier.profile : "",
    executionOutcomeStreamsBefore: executionOutcomeFrontier.streamsBefore,
    executionOutcomeStreamsAfter: executionOutcomeFrontier.streamsAfter,
    executionOutcomeIdentityBefore: executionOutcomeFrontier.identityBefore,
    executionOutcomeIdentityAfter: executionOutcomeFrontier.identityAfter,
    executionOutcomePreferredProfile,
    executionOutcomePreferredSelected,
    executionOutcomeStrategyProfile: stringValue(executionOutcomeHint.profile),
    executionOutcomeStrategySelected,
    learningCausalFailureRequested: learningCausalFailureClass,
    learningCausalFailureApplied,
    sourcePlayerFrontierHypothesisReady,
    sameRunSourceProfileSelected: Boolean(firstSourceProfile && causalProfile === firstSourceProfile),
    sameRunSourceProfile: firstSourceProfile,
    sameRunSourceOrigin: firstSourceProfile ? sourceFrontierOrigin : "",
    sameRunSourceRoles: firstSourceProfile ? Object.keys(sourceRouteCounts).sort() : [],
    sourcePlayerFrontierProfileSelected: (
      sourcePlayerFrontierHypothesisReady
      && postExhaustionHint.profile === "document_request_contract_mining_v2"
    ),
    repairScope: effectiveRepairTarget.scope,
    repairType: effectiveRepairTarget.repairType,
    repairEngine: effectiveRepairTarget.engine,
    pipelineStage: effectiveRepairTarget.pipelineStage,
    observedPipelineStage: stringValue(evidence.observedPipelineStage, "unknown"),
    targetCategories,
    censusStatus: stringValue(asRecord(candidate.censusPrior).status),
    censusPriorApplied: evidence.censusPriorApplied === true,
    censusPriorReason: stringValue(evidence.censusPriorReason),
    negativeMemoryMatches,
    experimentVariant,
    experimentGeneration,
    baseExperimentExhausted: experimentExhausted,
    experimentExhausted: (
      experimentExhausted
      && !strategyEscalated
      && !llmAdvisorProductionRescue
      && !llmAdvisorExplorationRescue
    ),
    strategyEscalated,
    forcePreferredRequested: forcePreferredProfile,
    forcePreferredSelected,
    crossWaveCausalReady,
    crossWaveCausalSelected,
    crossWaveCausalProfile: crossWaveCausalSelected ? stringValue(crossWave.profile) : "",
    crossWaveCausalFallbackSelected,
    crossWaveCausalFallbackProfile: crossWaveCausalFallbackSelected
      ? stringValue(crossWaveCausalHint.profile) : "",
    // Source-pinned FORCE refusal attribution. All values are finite,
    // bounded scheduler metadata; no request URLs or provider bytes.
    forcePreferredCandidateInstalled: forcePreferredCandidateProfiles.includes(forcePreferredProfile),
    forcePreferredEligible,
    forcePreferredSelectedEarly,
    forcePreferredEarlyHintProfile: stringValue(earlyForceHint.profile),
    forcePreferredProviderCurrentMemoryCount: providerCurrentMemory.length,
    forcePreferredProviderAttemptMemoryCount: providerAttemptMemory.length,
    forcePreferredPositiveReplayProfile: stringValue(positiveProgramReplayHint.profile),
    forcePreferredCausalBridge: forcePreferredMediaBridge,
    forcePlayerResponseContinuationBridge,
    forcePlayerResponseContinuationBridgeScope,
    forcePreferredCausalFailureClass: stringValue(forcePreferredCausalFailureClass),
    learningPreferredRequested: learningPreferredProfile,
    learningPreferredFailureClass,
    learningPreferredSelected,
    learningPreferredFallbackProfile: (
      learningPreferredFallbackSelectedEarly ? stringValue(earlyLearningHint.profile) : ""
    ),
    learningPreferredFallbackSelected: (
      learningPreferredFallbackSelectedEarly
      && postExhaustionHint.profile === earlyLearningHint.profile
    ),
    structuredExperiencePriorPresent,
    structuredSearchTransitionGapEligible,
    structuredExperiencePreferredProfile,
    structuredExperiencePreferredSelected,
    metaGapEscalated,
    architectureGapEscalation,
    providerPositiveProgramReplay: postExhaustionHint.profile === "provider_positive_program_replay_v1",
    positiveProgramFingerprint: stringValue(postExhaustionHint.positiveProgramFingerprint).toLowerCase(),
    strategyImplementationFingerprint: stringValue(postExhaustionHint.strategyImplementationFingerprint).toLowerCase(),
    postExhaustionStrategyProfile: postExhaustionHint.profile,
    postExhaustionStrategyMethod: postExhaustionHint.method,
    postExhaustionStrategyIndex: postExhaustionHint.index,
    postExhaustionSourceFailureClass: stringValue(postExhaustionHint.sourceFailureClass),
    postExhaustionCandidateProfiles,
    explorationChainEnabled: input.explorationChain === true,
    explorationModeEnabled: explorationMode,
    experimentRotationEvery: rotateEvery,
    experimentVariantCount: maxVariants,
    experimentGenerationLimit: learningMode ? maxLearningGenerations : finalVariantGeneration,
    llmAdvisorApplied: Boolean(llmAdvisorHint.profile),
    llmAdvisorRescue: llmAdvisorProductionRescue,
    llmAdvisorExplorationRescue,
    providerPositiveProgramProductionRescue,
    llmAdvisorStrategy: llmAdvisorHint.strategy,
    llmAdvisorProfile: llmAdvisorHint.profile,
    llmAdvisorConfidence: llmAdvisorHint.confidence,
    llmAdvisorSourceFailureClass: llmAdvisorHint.sourceFailureClass,
    llmAdvisorFailureCompatibility: llmAdvisorHint.failureCompatibility,
    llmAdvisorExperiment: llmAdvisorHint.experiment,
    llmAdvisorExperimentFingerprint: llmAdvisorHint.experimentFingerprint,
    llmAdvisorGuidanceKind: llmAdvisorHint.guidanceKind,
    llmAdvisorLocalForceAmbiguous: llmAdvisorHint.localForceAmbiguous === true,
    llmAdvisorMetaGapGeneration: finiteNumber(llmAdvisorHint.metaGapGeneration, -1),
    historicalStrategyProfile: historicalHint.profile,
    historicalStrategyCase: historicalHint.caseId,
    historicalSolutionClass: historicalHint.solutionClass,
    learningDisposition: effectiveRepairTarget.learningDisposition,
    capabilityStrategy,
    signature,
    action: effectiveAction,
    exitReason: effectiveExitReason,
    hypotheses: effectiveHypotheses.map((row) => ({
      id: stringValue(row.id),
      capabilities: stringArray(row.capabilities),
      clientVersions: asRecord(row.clientVersions ?? row.runtimeVersions),
      actions: stringArray(row.actions),
      profile: stringValue(row.profile) || null,
      learned: row.learned === true,
      maturity: row.maturity ?? null,
      transferScore: finiteNumber(row.transferScore, 0),
      confidence: finiteNumber(row.confidence, 0),
    })).filter((row) => row.id),
    allowedProfiles,
    sourceStructuralProfileSelected,
    sourceStructuralProfile: sourceStructuralProfileSelected ? staticProfile : "",
    sourceStructuralProfileFingerprint: sourceStructuralProfileSelected ? staticFingerprint : "",
    budget: asRecord(plan.budget),
    fallbackPolicy: stringValue(plan.fallbackPolicy, "lkg_only_after_repair_budget"),
    coreMutationPolicy: stringValue(plan.coreMutationPolicy, "proposal_only"),
    skillPolicy: maturity,
  };
}

function deferredPlannerError(item, error) {
  const candidate = asRecord(item.candidate);
  const learningMode = stringValue(input.mode, "quick") === "learning";
  return {
    brainVersion: BRAIN_CONTROL_PLANE_VERSION,
    providerId: stringValue(candidate.canonical_id ?? candidate.upstream_id).toLowerCase(),
    failureClass: "unknown_failure",
    repairScope: learningMode ? "learning" : "deferred",
    repairType: "architecture_gap",
    repairEngine: learningMode ? "brain_learning_lab" : "independent_learning_queue",
    pipelineStage: learningMode ? "learning" : "deferred_learning",
    observedPipelineStage: "unknown",
    learningDisposition: learningMode ? "propose_new_or_evolved_core_type" : "queue_for_independent_learning",
    capabilityStrategy: "unknown",
    signature: null,
    action: "deferred_retry",
    exitReason: "planner_item_error",
    hypotheses: [],
    allowedProfiles: [],
    budget: policyBudget(),
    fallbackPolicy: "lkg_only_after_repair_budget",
    coreMutationPolicy: "proposal_only",
    skillPolicy: maturity,
    plannerErrorClass: safeErrorClass(error),
  };
}

function policyBudget() {
  return {
    maxHypotheses: finiteNumber(production.maxHypotheses, 3),
    maxMutations: finiteNumber(production.maxMutationsPerProvider, 2),
    maxRepeatedSignature: finiteNumber(production.maxRepeatedSignature, 2),
    maxGeneratedBytes: finiteNumber(production.maxGeneratedBytesPerProvider, 180000),
    maxElapsedMs: finiteNumber(production.maxElapsedMsPerProvider, 45000),
  };
}

function readJsonFile(filename, fallback) {
  try {
    return JSON.parse(fs.readFileSync(filename, "utf8"));
  } catch (_error) {
    return fallback;
  }
}

function buildRuntimeCompatibility(matrixValue) {
  const matrix = asRecord(matrixValue);
  const universe = new Set(stringArray(matrix.capability_universe));
  const clientEntries = Object.entries(asRecord(matrix.clients)).filter(([, row]) => isRecord(row));
  if (!universe.size || !clientEntries.length) {
    throw new Error("nuvio_runtime_compatibility_matrix_missing");
  }
  const supportedSets = clientEntries.map(([, row]) => new Set(stringArray(row.brain_capabilities)));
  const supportedCapabilities = [...universe].filter((capability) => supportedSets.every((set) => set.has(capability))).sort();
  const supported = new Set(supportedCapabilities);
  const clients = {};
  for (const [clientId, row] of clientEntries) {
    const supportedRange = asRecord(row.supported_version_code);
    const baseline = asRecord(row.baseline);
    const current = asRecord(row.current_audited);
    clients[clientId] = {
      family: stringValue(row.family),
      baselineVersion: stringValue(baseline.version_name),
      baselineVersionCode: finiteNumber(baseline.version_code, 0),
      currentVersion: stringValue(current.version_name),
      currentVersionCode: finiteNumber(current.version_code, 0),
      supportedMinVersionCode: finiteNumber(supportedRange.min, 0),
      supportedMaxVersionCode: finiteNumber(supportedRange.max, 0),
    };
  }
  return {
    matrixVersion: finiteNumber(matrix.schema_version, 1),
    supportedCapabilities,
    invalidCapabilities: [...universe].filter((capability) => !supported.has(capability)).sort(),
    clients,
  };
}

function normalizeLearnedSkills(value) {
  if (Array.isArray(value)) return value.filter(isRecord);
  if (isRecord(value)) return Object.values(value).filter(isRecord);
  return [];
}

function learnedSkillTransferEligible(skill) {
  if (skill.validated !== true) return false;
  if (stringValue(skill.maturity, "experimental") !== stringValue(skillTransfer.maturity, "trusted")) return false;
  const minimumConfidence = finiteNumber(skillTransfer.minimumConfidence, finiteNumber(maturity.minimumConfidence, 0.8));
  const minimumProviders = Math.max(1, finiteNumber(skillTransfer.minimumDistinctProviders, finiteNumber(maturity.trustedProviders, 2)));
  if (finiteNumber(skill.confidence, 0) < minimumConfidence) return false;
  if (stringArray(skill.providers).length < minimumProviders) return false;
  return true;
}

function learnedSkillFamilyPriorEligible(skill, { capabilityStrategy, observedPipelineStage }) {
  if (skillTransfer.provisionalFamilyPriorEnabled !== true) return false;
  if (skill.familyPriorOnly !== true || skill.validated !== true) return false;
  const minimumConfidence = finiteNumber(skillTransfer.minimumConfidence, finiteNumber(maturity.minimumConfidence, 0.8));
  const minimumSuccesses = Math.max(1, finiteNumber(skillTransfer.provisionalMinimumSuccesses, 1));
  const maximumFailures = Math.max(0, finiteNumber(skillTransfer.provisionalMaximumFailures, 0));
  if (finiteNumber(skill.confidence, 0) < minimumConfidence) return false;
  if (finiteNumber(skill.successCount, 0) < minimumSuccesses) return false;
  if (finiteNumber(skill.failureCount, 0) > maximumFailures) return false;
  const strategies = stringArray(skill.capabilityStrategies).map((value) => value.toLowerCase());
  const currentStrategy = stringValue(capabilityStrategy).toLowerCase();
  if (skillTransfer.provisionalRequireCapabilityStrategy !== false) {
    if (!currentStrategy || !strategies.includes(currentStrategy)) return false;
  }
  const stages = stringArray(skill.observedPipelineStages).map((value) => value.toLowerCase());
  const currentStage = stringValue(observedPipelineStage).toLowerCase();
  if (skillTransfer.provisionalRequireObservedStage === true && stages.length) {
    if (!currentStage || !stages.includes(currentStage)) return false;
  }
  return true;
}

function learnedSkillTransferScore({
  providerId, signature, capabilityStrategy, observedPipelineStage,
  providers, signatures, strategies, stages, confidence, successCount, failureCount,
  sameProviderPositiveProgram = false,
}) {
  let score = finiteNumber(skillTransfer.genericFailureClassBase, 15);
  if (sameProviderPositiveProgram) {
    // Provider-local strict positive proof outranks exploratory/global priors
    // for that same provider in Repair or Learning. It remains a candidate only:
    // current-byte playback, identity and non-regression gates still decide.
    score += finiteNumber(skillTransfer.sameProviderPositiveProgramBonus, 1000);
  }
  if (signature && signatures.includes(signature)) score += finiteNumber(skillTransfer.exactSignatureBonus, 100);
  if (capabilityStrategy && strategies.includes(capabilityStrategy)) score += finiteNumber(skillTransfer.capabilityStrategyBonus, 40);
  if (observedPipelineStage && stages.includes(String(observedPipelineStage).toLowerCase())) score += finiteNumber(skillTransfer.observedStageBonus, 20);
  if (providerId && providers.includes(providerId)) score += finiteNumber(skillTransfer.providerPriorBonus, 10);
  score += Math.round(Math.max(0, Math.min(1, confidence)) * 20);
  score += Math.min(20, Math.max(0, successCount) * 2);
  score -= Math.max(0, failureCount) * finiteNumber(skillTransfer.failedSkillPenalty, 12);
  return score;
}

function resolveRepairTarget(failureClass, capabilityStrategy, observedPipelineStage, mode) {
  const table = asRecord(coreRepairConfig.failureClasses);
  const row = asRecord(table[stringValue(failureClass, "unknown_failure")]);
  const configuredScope = stringValue(row.scope, "learning");
  const learningMode = stringValue(mode, "quick") === "learning";
  if (configuredScope === "learning" && !learningMode) {
    return {
      scope: "deferred",
      repairType: stringValue(row.repairType, "architecture_gap"),
      engine: "independent_learning_queue",
      pipelineStage: "deferred_learning",
      profiles: [],
      capabilityStrategy: stringValue(capabilityStrategy, "unknown"),
      learningDisposition: "queue_for_independent_learning",
      observedPipelineStage: stringValue(observedPipelineStage, "unknown"),
    };
  }
  return {
    scope: configuredScope,
    repairType: stringValue(row.repairType, "architecture_gap"),
    engine: stringValue(row.engine, "brain_learning_lab"),
    pipelineStage: stringValue(row.pipelineStage, "learning"),
    profiles: stringArray(row.profiles),
    capabilityStrategy: stringValue(capabilityStrategy, "unknown"),
    learningDisposition: configuredScope === "learning"
      ? "propose_new_or_evolved_core_type"
      : configuredScope === "none"
        ? "none"
        : learningMode
          ? "observe_core_type_then_explore_if_unresolved"
          : "core_repair_only",
    observedPipelineStage: stringValue(observedPipelineStage, "unknown"),
  };
}

function profilesForRepairTarget(plan, repairTarget) {
  if (stringValue(plan.action) !== "probe-targeted-repair") return [];
  if (
    repairTarget.scope !== "capability"
    && !new Set(["evolved_strategy", "synthesized_strategy"]).has(
      stringValue(repairTarget.repairType),
    )
  ) return [];
  const transferred = asArray(plan.hypotheses)
    .filter((row) => isRecord(row) && row.learned === true)
    .sort((a, b) => finiteNumber(b.transferScore, 0) - finiteNumber(a.transferScore, 0))
    .map((row) => stringValue(row.profile))
    .filter(Boolean);
  const explicit = stringArray(repairTarget.profiles);
  // An explicitly selected evolved strategy is the causal experiment being
  // tested now. A strict same-provider positive replay is even narrower: its
  // exact program fingerprint owns this attempt, so generic learned fallbacks
  // must not share the same bounded experiment and blur attribution.
  if (stringValue(repairTarget.learningDisposition) === "replay_strict_same_provider_positive_program") {
    return [...new Set(explicit)];
  }
  return new Set(["evolved_strategy", "synthesized_strategy"]).has(
    stringValue(repairTarget.repairType),
  )
    ? [...new Set([...explicit, ...transferred])]
    : [...new Set([...transferred, ...explicit])];
}

function applyCensusPrior(rawEvidence, candidate) {
  const evidence = { ...asRecord(rawEvidence) };
  const prior = asRecord(candidate.censusPrior);
  const status = stringValue(prior.status).toUpperCase();
  if (!status) return evidence;

  const currentFailure = classifyFailure(evidence);
  const currentStage = stringValue(evidence.observedPipelineStage, "unknown").toLowerCase();
  const dynamicVariant = asRecord(prior.dynamicVariantCoverage);
  const dynamicVariantFailure = canonicalFailureClass(dynamicVariant.failureClass);
  const safetyFirst = new Set([
    "identity_mismatch", "short_media", "audio_track_gap",
    "playback_decoder", "playback_parser", "playback_duration_unknown",
  ]);
  const safetyOrSuccess = new Set([
    "identity_mismatch", "structured_parse_gap", "runtime_contract_drift",
    "media_validation_gap", "playback_context_gap", "playback_http_access",
    "playback_http_gone", "playback_rate_limited", "playback_http_upstream",
    "playback_http_response", "playback_timeout", "playback_dns", "playback_tls",
    "playback_parser", "playback_decoder", "playback_io", "playback_live_window",
    "playback_runtime_setup", "playback_player_error", "playback_duration_unknown",
    "short_media", "audio_track_gap",
  ]);
  if (safetyOrSuccess.has(currentFailure)) return evidence;

  const withPrior = (failureClass, stage, reason) => ({
    ...evidence,
    forcedFailureClass: failureClass,
    observedPipelineStage: pipelineStageRank(stage) > pipelineStageRank(currentStage) ? stage : currentStage,
    censusPriorApplied: true,
    censusPriorReason: reason,
  });

  if (
    dynamicVariantFailure === "variant_coverage_gap"
    && dynamicVariant.repairTargetAuthority === true
    && !safetyFirst.has(currentFailure)
  ) {
    return withPrior(
      "variant_coverage_gap",
      "player",
      "current_sharded_fanout_gap_outranks_sandbox_runtime_empty_or_transport_relabel",
    );
  }

  if (status === "CHAIN REACHED") {
    // Census is a floor, never a ceiling. Once the current bytes reproduce the
    // historical player depth, let fresher causal evidence drive the next
    // repair instead of pinning it forever to chain_terminal_gap.
    if (pipelineStageRank(currentStage) >= pipelineStageRank("player")) {
      // Real Fast #49398786431 demonstrated unknown_failure + zero authorized
      // experiments despite a later player/route frontier. A stage observation
      // is diagnostic depth, NOT playable media or identity proof. When the
      // current classification itself is unknown, name the missing terminal
      // capability instead of silently abandoning the executable plan.
      if (currentFailure === "unknown_failure") {
        return withPrior(
          "media_extraction_gap",
          currentStage,
          "observed_player_but_unclassified_terminal_gap",
        );
      }
      return evidence;
    }
    return withPrior(
      "chain_terminal_gap",
      "player",
      "census_chain_reached_forbids_regression_to_search_or_detail",
    );
  }
  if (status === "ROUTE PROVEN") {
    if (pipelineStageRank(currentStage) >= pipelineStageRank("detail")) {
      if (currentFailure === "unknown_failure") {
        return withPrior(
          pipelineStageRank(currentStage) >= pipelineStageRank("player")
            ? "media_extraction_gap" : "route_proven_gap",
          currentStage,
          "observed_route_but_unclassified_terminal_gap",
        );
      }
      return evidence;
    }
    return withPrior(
      "route_proven_gap",
      "detail",
      "census_route_proof_forbids_rediscovering_search",
    );
  }
  if (status === "CANDIDATE OK") {
    if (currentFailure === "transport_blocked" || currentFailure === "dns_unreachable") return evidence;
    if (pipelineStageRank(currentStage) >= pipelineStageRank("player")) return evidence;
    return withPrior(
      "candidate_replay_gap",
      "player",
      "census_candidate_playback_requires_current_byte_reproduction",
    );
  }
  if (status === "PROVIDER NETWORK BLOCKED") {
    // A fresh successful provider-stage request supersedes yesterday's negative
    // transport diagnosis. Keep the historical status as census context, but
    // do not drag a now-reachable provider back to the transport layer.
    if (pipelineStageRank(currentStage) >= pipelineStageRank("search")) return evidence;
    return withPrior(
      "provider_transport_gap",
      currentStage === "unknown" ? "source" : currentStage,
      "census_network_block_requires_transport_before_parser_mutation",
    );
  }
  return evidence;
}


function deriveEvidence(candidate, result) {
  const status = stringValue(result.status, "runtime_error");
  const tests = asArray(result.tests).filter(isRecord);
  const evidence = asRecord(result.evidence);
  const requiredCategories = [...new Set(
    stringArray(evidence.required_fixture_categories)
      .map((value) => value.toLowerCase())
      .filter(Boolean),
  )];
  const healthyCategories = new Set(
    stringArray(evidence.healthy_fixture_categories)
      .map((value) => value.toLowerCase())
      .filter(Boolean),
  );
  const missingCategories = requiredCategories.filter((value) => !healthyCategories.has(value));
  const missingSet = new Set(missingCategories);
  const testCategory = (row) => {
    const fixture = asRecord(row.fixture);
    return stringValue(fixture.category ?? fixture.mediaType).toLowerCase();
  };
  const missingCategoryTests = missingCategories.length
    ? tests.filter((row) => missingSet.has(testCategory(row)))
    : [];
  const zeroYieldMissingTests = missingCategoryTests.filter((row) => (
    finiteNumber(row.streams_playable, 0) <= 0
    && finiteNumber(row.stream_count ?? row.streams_returned, 0) <= 0
  ));
  const nonHealthyMissingTests = missingCategoryTests.filter((row) => (
    finiteNumber(row.streams_playable, 0) <= 0
    || stringValue(row.status).toLowerCase() !== "healthy"
  ));
  const diagnosticTests = missingCategories.length
    ? (
        zeroYieldMissingTests.length
          ? zeroYieldMissingTests
          : nonHealthyMissingTests.length
            ? nonHealthyMissingTests
            : missingCategoryTests.length
              ? missingCategoryTests
              : tests
      )
    : tests;
  const aggregatePlayable = finiteNumber(
    evidence.streams_playable,
    maxNumber(tests.map((row) => row.streams_playable)),
  );
  const playable = missingCategories.length
    ? 0
    : aggregatePlayable;
  const returned = missingCategories.length
    ? maxNumber(diagnosticTests.map((row) => row.stream_count ?? row.streams_returned))
    : finiteNumber(evidence.streams_returned, maxNumber(tests.map((row) => row.stream_count ?? row.streams_returned)));
  const failureText = diagnosticTests.map((row) => {
    const details = asRecord(row.error_details);
    return `${stringValue(row.failure_class)} ${stringValue(row.status)} ${stringValue(details.code)} ${stringValue(details.message)}`;
  }).join(" ").toLowerCase();
  const observations = diagnosticTests.flatMap((row) => asArray(row.network_observations).filter(isRecord));
  const statuses = observations.map((row) => Number(row.status)).filter(Number.isFinite);
  const providerObservations = observations.filter((row) => row.infrastructure !== true);
  const providerStatuses = providerObservations.map((row) => Number(row.status)).filter(Number.isFinite);
  const blocked = providerStatuses.find((code) => [401, 403, 407, 429, 451].includes(code));
  const gone = providerStatuses.find((code) => [404, 410].includes(code));
  const terminalMediaFailures = providerObservations.filter((row) => {
    const code = Number(row.status);
    return ([401, 403, 407, 429, 451, 404, 410].includes(code) && isTerminalMediaObservation(row));
  });
  const terminalMediaStatuses = terminalMediaFailures.map((row) => Number(row.status)).filter(Number.isFinite);
  const providerSuccessObserved = providerObservations.some((row) => {
    const code = Number(row.status);
    return code >= 200 && code < 300 && row.source_challenge !== true
      && !isTerminalMediaObservation(row);
  });
  const challengeOnly = returned === 0 && !providerSuccessObserved
    && providerObservations.some((row) => row.source_challenge === true);
  // Source-driven Brain routing: this marker comes from the actual response
  // consumed by the provider worker. Neither a request title nor a generic
  // search-page iframe can authorize an extractor/identity repair.
  const sourceOwnedPlayerMarkup = providerObservations.some((row) => (
    row.ok === true
    && Number(row.status) >= 200 && Number(row.status) < 300
    && row.source_challenge !== true
    && ["detail", "content_lookup", "episode", "player", "embed"].includes(
      stringValue(row.stage).toLowerCase()
    )
    && asRecord(row.source_shape).kind === "html"
    && asRecord(row.source_shape).hasPlayerSource === true
  ));
  const sourceOwnedTerminalJson = providerObservations.some((row) => {
    const shape = asRecord(row.source_shape);
    const roles = stringArray(shape.roles);
    return row.ok === true
      && Number(row.status) >= 200 && Number(row.status) < 300
      && row.source_challenge !== true
      && ["detail", "content_lookup", "episode", "player", "embed"].includes(stringValue(row.stage).toLowerCase())
      && shape.kind === "json"
      && roles.includes("address_field")
      && (roles.includes("media") || roles.includes("source"));
  });
  const sourceOwnedEpisodeJson = providerObservations.some((row) => {
    const shape = asRecord(row.source_shape);
    const roles = stringArray(shape.roles);
    return row.ok === true
      && Number(row.status) >= 200 && Number(row.status) < 300
      && row.source_challenge !== true
      && ["detail", "content_lookup", "episode", "season"].includes(stringValue(row.stage).toLowerCase())
      && shape.kind === "json"
      && (roles.includes("episode") || roles.includes("season"));
  });
  const sourceProofFrontier = asRecord(result.sourceProofFrontier);
  const sameRunRouteFrontier = (
    sourceProofFrontier.sameRun === true
    && sourceProofFrontier.providerResponseObserved === true
    && sourceProofFrontier.publicationAuthority === false
    && sourceProofFrontier.identityVerified === false
    && sourceProofFrontier.mediaVerified === false
  );
  const sourceRouteRoles = sameRunRouteFrontier
    ? asRecord(sourceProofFrontier.roleCounts) : {};
  const fixture = asRecord(diagnosticTests[0]?.fixture ?? tests[0]?.fixture);
  const observedPipelineStage = highestObservedPipelineStage(observations, tests, returned, playable);
  const metadata = asRecord(candidate.metadata);
  const supportedTypes = stringArray(metadata.supportedTypes);
  const mediaType = stringValue(fixture.category ?? fixture.mediaType ?? supportedTypes[0], "movie").toLowerCase();
  // Unknown source metadata is NOT a wrong episode. Earlier /identity/
  // treated "insufficient_identity_metadata" as a contradiction; the
  // resulting quarantine also hid the actual missing provenance.
  const contradictionSignals = /(?:identity[_ -]?(?:mismatch|contradiction)|duration[_ -]?(?:identity[_ -]?)?mismatch|wrong[_ -]?(?:content|episode|season[_ -]?episode)|(?:forbidden|strong)[_ -]?title[_ -]?(?:alias|mismatch)|media[_ -]?filename[_ -]?title[_ -]?mismatch|provider[_ -]?(?:tmdb[_ -]?route|source[_ -]?(?:title|coordinate))[_ -]?mismatch|movie[_ -]?row[_ -]?is[_ -]?episode)/;
  const identityContradiction =
    finiteNumber(evidence.identity_contradiction_count, 0) > 0
    || finiteNumber(evidence.duration_identity_mismatch_count, 0) > 0
    || contradictionSignals.test(failureText);
  // Only an independent per-fixture positive-with-unknown-identity verdict
  // opens a Learning hypothesis. Do not trust request-derived titles, missing
  // metadata alone, raw stream counts or a naked HTTP 200.
  const explicitlyUnverified = diagnosticTests.some((row) =>
    ["playable_unverified", "identity_unverified"].includes(stringValue(row.status).toLowerCase())
    && finiteNumber(row.streams_playable, 0) > 0
    && finiteNumber(row.identity_match_count, 0) === 0
    && finiteNumber(row.identity_contradiction_count, 0) === 0
  );
  const invoked = !/not[_ -]?invoked|invalid[_ -]?request[_ -]?argument|object%20object|object object/.test(failureText);
  const structuredParseFailure = status === "runtime_error" && playable === 0 && /(?:json(?:\.parse)?|syntaxerror|structured)[^\n]{0,120}(?:unexpected|invalid|escape|unterminated|control character|parse)|(?:unexpected token|bad escape|invalid json)/.test(failureText);
  const contractDrift = status === "runtime_error" && /invalid[_ -]?request[_ -]?argument|object%20object|object object|signature|argument/.test(failureText);
  const audioTrackGap = /(?:missing|no|without)[_ -]?(?:usable[_ -]?)?audio|audio[_ -]?(?:track|stream)[_ -]?(?:missing|absent|gap)|silent[_ -]?media/.test(failureText);
  // A playable stream with explicitly unverified identity is an identity gap,
  // even when another required lane is still missing or the fixture itself is
  // labelled healthy. This keeps the aggregate identity counters authoritative
  // instead of letting a secondary terminal 404 (an unrelated wrong-content
  // link) relabel the provider as a playback-context failure.
  const identityUnverifiedPlayable = aggregatePlayable > 0
    && finiteNumber(evidence.identity_verified_streams, 0) === 0
    && finiteNumber(evidence.identity_unverified_streams, 0) > 0
    && !identityContradiction;

  if (audioTrackGap) return { invoked, audioTrackGap: true, request: { mediaType }, observedPipelineStage };
  if (identityUnverifiedPlayable) {
    return { invoked, contractDrift, playableStreams: aggregatePlayable,
      contentIdentityGap: true,
      request: { mediaType }, observedPipelineStage,
      stages: { validation: { attempted: true, playable: true, playableCount: aggregatePlayable, statuses } } };
  }
  if (playable > 0 && !identityContradiction && missingCategories.length === 0) {
    return { invoked, contractDrift, playableStreams: playable,
      contentIdentityGap: explicitlyUnverified,
      request: { mediaType }, observedPipelineStage,
      stages: { validation: { attempted: true, playable: true, playableCount: playable, statuses } } };
  }
  if (identityContradiction) return { invoked, suspicious: true, request: { mediaType }, observedPipelineStage };
  if (structuredParseFailure) return { invoked, structuredParseFailure: true, request: { mediaType }, observedPipelineStage };
  if (status === "provider_unreachable" && /dns|enotfound|eai_again|getaddrinfo/.test(failureText)) {
    return { invoked, dns: { ok: false }, request: { mediaType }, observedPipelineStage };
  }
  if (returned > 0) {
    return {
      invoked, contractDrift, request: { mediaType }, observedPipelineStage, playableStreams: 0,
      stages: {
        player: { attempted: true, found: true },
        media: { attempted: true, found: true, streamCount: returned },
        validation: { attempted: true, observed: true, playable: false, playableCount: 0, statuses: statuses.length ? statuses : [gone || blocked || 200] },
      },
    };
  }
  if (terminalMediaStatuses.length && providerSuccessObserved) {
    return {
      invoked, contractDrift, request: { mediaType }, observedPipelineStage, playableStreams: 0,
      stages: {
        player: { attempted: true, found: true },
        media: { attempted: true, found: true, streamCount: 0 },
        validation: { attempted: true, observed: true, playable: false, playableCount: 0, statuses: terminalMediaStatuses },
      },
    };
  }
  if (status === "blocked" || blocked || challengeOnly) {
    // Keep the *real* HTTP status (200 for an interstitial). Separate
    // consumed-response challenge classification from transport response code.
    // A verification page is not evidence that the source reader was reached.
    return { invoked, dns: { ok: true }, request: { mediaType },
      observedPipelineStage: challengeOnly ? "source" : observedPipelineStage,
      stages: { homepage: {
        status: blocked || (challengeOnly ? 200 : 403),
        challenge: challengeOnly,
      } },
    };
  }
  // A real detail/episode/player HTML response contains an actual iframe,
  // <video> or <source> reference but yielded no media. Repair the missing
  // terminal extractor instead of replaying the generic search profile.
  // This is a non-authoritative Brain hypothesis: exact episode identity and
  // native media must still pass independently before promotion.
  if ((sourceOwnedPlayerMarkup || sourceOwnedTerminalJson) && returned === 0 && !blocked && !gone) {
    return {
      invoked, request: { mediaType }, observedPipelineStage: "player",
      sourceResponseArchetype: sourceOwnedTerminalJson ? "source_json_media_unresolved" : "source_html_player_unresolved",
      sourceResponseProofAuthority: false,
      stages: {
        player: { attempted: true, found: true },
        media: { attempted: true, found: false },
      },
    };
  }
  // A real episode/season response without a terminal proves a traversal
  // frontier, not the requested episode identity. The Brain must discover and
  // validate exact source-owned S/E before it can promote a media stream.
  if (sourceOwnedEpisodeJson && !sourceOwnedTerminalJson
      && (mediaType === "tv" || mediaType === "anime")
      && returned === 0 && !blocked && !gone) {
    return {
      invoked, request: { mediaType }, observedPipelineStage: "episode",
      sourceResponseArchetype: "source_json_episode_unresolved",
      sourceResponseProofAuthority: false,
      stages: {
        search: { attempted: true, status: 200, matches: 1 },
        detail: { attempted: true, found: true },
        episode: { attempted: true, found: false },
      },
    };
  }
  // Fast/source-proof and Deep use different bounded fixture sets. Do not lose
  // a SAME-RUN verified HTTP stage simply because Deep used a different title
  // or client context. Route roles are planning priors only: no catalogue ID,
  // returned stream, player content or video is inferred from an HTTP 200.
  if (sameRunRouteFrontier && !blocked && !gone && !identityContradiction
      && returned === 0 && ["no_streams", "reachable", "degraded"].includes(status)) {
    const playerRoute = finiteNumber(sourceRouteRoles.player, 0) > 0;
    const sourceRoute = finiteNumber(sourceRouteRoles.source, 0) > 0
      || finiteNumber(sourceRouteRoles.embed, 0) > 0;
    const detailRoute = finiteNumber(sourceRouteRoles.detail, 0) > 0
      || finiteNumber(sourceRouteRoles.episode, 0) > 0;
    if (playerRoute) {
      return {
        invoked, request: { mediaType },
        forcedFailureClass: "media_extraction_gap",
        observedPipelineStage: "player",
        sourceResponseArchetype: "same_run_player_route_unresolved",
        sourceResponseProofAuthority: false,
        stages: { player: { attempted: true, found: true },
          media: { attempted: true, found: false } },
      };
    }
    if (sourceRoute || detailRoute) {
      return {
        invoked, request: { mediaType },
        forcedFailureClass: "player_gap",
        observedPipelineStage: sourceRoute ? "episode" : "detail",
        sourceResponseArchetype: "same_run_detail_or_source_route_unresolved",
        sourceResponseProofAuthority: false,
        stages: { detail: { attempted: true, found: true },
          player: { attempted: true, found: false } },
      };
    }
  }
  if (/episode/.test(failureText)) {
    return { invoked, request: { mediaType: mediaType === "movie" ? "tv" : mediaType }, observedPipelineStage, stages: { search: { attempted: true, status: 200, matches: 1 }, identity: { attempted: true, matched: true }, detail: { attempted: true, found: true }, episode: { attempted: true, found: false } } };
  }
  if (/player|iframe|embed/.test(failureText) && pipelineStageRank(observedPipelineStage) < pipelineStageRank("player")) {
    return { invoked, request: { mediaType }, observedPipelineStage, stages: { player: { attempted: true, found: false } } };
  }
  if (pipelineStageRank(observedPipelineStage) >= pipelineStageRank("player") && returned === 0) {
    return { invoked, request: { mediaType }, observedPipelineStage, stages: { player: { attempted: true, found: true }, media: { attempted: true, found: false } } };
  }
  if (/media|stream|hls|dash|m3u8|mp4/.test(failureText) && !/no[_ -]?streams?/.test(failureText)) {
    return { invoked, request: { mediaType }, observedPipelineStage, stages: { player: { attempted: true, found: true }, media: { attempted: true, found: false } } };
  }
  if (gone || /provider_http_error|404|410|no[_ -]?streams?|runtime_empty/.test(failureText) || ["no_streams", "reachable", "degraded", "unavailable", "provider_unreachable"].includes(status)) {
    return { invoked, request: { mediaType }, observedPipelineStage, stages: { search: { attempted: true, status: gone || 200, matches: 0 } } };
  }
  return { invoked, contractDrift, request: { mediaType }, observedPipelineStage, playableStreams: 0 };
}

function pipelineStageRank(stage) {
  const order = ["unknown", "source", "provider", "search", "detail", "episode", "player", "media", "reader"];
  const index = order.indexOf(stringValue(stage, "unknown"));
  return index >= 0 ? index : 0;
}

function highestObservedPipelineStage(observations, tests, returned, playable) {
  let stage = "provider";
  const bump = (candidate) => {
    if (pipelineStageRank(candidate) > pipelineStageRank(stage)) stage = candidate;
  };
  for (const row of observations) {
    const value = stringValue(row.stage).toLowerCase();
    if (/^(?:origin_probe|homepage|dns)$/.test(value)) bump("source");
    else if (/^(?:search|catalogue)$/.test(value)) bump("search");
    else if (/^(?:content_lookup|detail)$/.test(value)) bump("detail");
    else if (/^(?:episode|season)$/.test(value)) bump("episode");
    else if (/^(?:player|embed)$/.test(value)) bump("player");
    else if (/^(?:media|stream|hls|dash)$/.test(value)) bump("media");
    else if (/^(?:reader|playback|validation)$/.test(value)) bump("reader");
  }
  for (const row of tests) {
    const failure = stringValue(row.failure_class).toLowerCase();
    if (/reader|playback|decoder|audio|duration/.test(failure)) bump("reader");
    else if (/media|stream|hls|dash/.test(failure) && !/no[_ -]?streams?/.test(failure)) bump("media");
    else if (/player|iframe|embed/.test(failure)) bump("player");
    else if (/episode|season/.test(failure)) bump("episode");
  }
  if (finiteNumber(returned, 0) > 0) bump("media");
  if (finiteNumber(playable, 0) > 0) bump("reader");
  return stage;
}

function isTerminalMediaObservation(row) {
  const stage = stringValue(row.stage).toLowerCase();
  if (/^(?:media|stream|playback|validation|hls|dash)$/.test(stage)) return true;
  const locator = [row.url, row.path, row.path_pattern, row.pathPattern]
    .map((value) => stringValue(value))
    .join(" ")
    .toLowerCase();
  return /\.(?:m3u8|mpd|mp4|mkv|webm)(?:[?&#\s]|$)/.test(locator) || /\/(?:hls|hls2)\//.test(locator);
}

function asRecord(value) {
  return isRecord(value) ? value : {};
}
function isRecord(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}
function asArray(value) {
  return Array.isArray(value) ? value : [];
}
function stringArray(value) {
  if (Array.isArray(value)) return value.map((item) => stringValue(item)).filter(Boolean);
  const scalar = stringValue(value);
  return scalar ? [scalar] : [];
}
function stringValue(value, fallback = "") {
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return fallback;
}
function finiteNumber(value, fallback = 0) {
  const number = Number(value);
  return Number.isFinite(number) ? number : Number(fallback) || 0;
}
function maxNumber(values) {
  const numbers = values.map(Number).filter(Number.isFinite);
  return numbers.length ? Math.max(0, ...numbers) : 0;
}
function safeErrorClass(error) {
  const name = stringValue(error?.name, "Error");
  return /^[A-Za-z0-9_.-]{1,64}$/.test(name) ? name : "Error";
}
