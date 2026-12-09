#!/usr/bin/env node
import assert from "node:assert/strict";
import fs from "node:fs";
import { profileGeneratorFingerprintMaterial as generatorMaterial, profileRuntimeFingerprintMaterial as material, postExhaustionStrategyProfiles } from "../src/strategy-fingerprint.mjs";

const source = [
  "prefix",
  "POST_EXHAUSTION_STRATEGY_PROFILES = {",
  '    "route_transition_graph_v2",',
  "}",
  '    if new_strategy_id == "route_transition_graph_v2":',
  '        search_paths = ["parent"]',
  '    elif new_strategy_id == "peer_v1":',
  '        search_paths = ["peer"]',
  "",
  "    shared_runtime_call()",
  "",
].join("\n");
const expanded = source
  .replace('    "route_transition_graph_v2",\n',
    '    "route_transition_graph_v2",\n    "route_transition_graph_v3",\n')
  .replace('    elif new_strategy_id == "peer_v1":',
    '    elif new_strategy_id == "route_transition_graph_v3":\n'
      + '        search_paths = ["new"]\n'
      + '    elif new_strategy_id == "peer_v1":');
for (const existing of ["route_transition_graph_v2", "peer_v1", "html_class_token_exact_v1"]) {
  assert.equal(material(source, existing), material(expanded, existing),
    `new Brain sibling must not invalidate previously executed ${existing}`);
}
assert.notEqual(material(source, "route_transition_graph_v2"),
  material(expanded, "route_transition_graph_v3"));
assert.notEqual(material(source, "route_transition_graph_v2"),
  material(expanded.replace('["parent"]', '["changed"]'), "route_transition_graph_v2"));
assert.notEqual(material(source, "route_transition_graph_v2"),
  material(source.replace("shared_runtime_call()", "changed_shared_runtime_call()"),
    "route_transition_graph_v2"));

// Exercise the actual current repository runtime. New profile registration
// must not change the fingerprint of old Brain Lego strategies.
const live = fs.readFileSync("scripts/adaptive_runtime/runtime_repair.py", "utf8");
assert(live.includes('elif new_strategy_id == "route_transition_graph_v3":'));
const extra = live
  .replace('    "route_transition_graph_v3",\n',
    '    "route_transition_graph_v3",\n    "hypothetical_future_v4",\n')
  .replace('    elif new_strategy_id == "route_transition_graph_v3":',
    '    elif new_strategy_id == "hypothetical_future_v4":\n'
      + "        search_paths = []\n"
      + '    elif new_strategy_id == "route_transition_graph_v3":');
for (const existing of [
  "html_class_token_exact_v1", "route_transition_graph_v1",
  "route_transition_graph_v2", "route_transition_graph_v3",
]) {
  assert.equal(material(live, existing), material(extra, existing),
    `live ${existing} fingerprint changed because of unrelated sibling`);
}

// A behavior flag added to the shared option-finalization block must refresh
// only the profile whose behavior actually changed. Otherwise one new
// response-shape capability would make unrelated exhausted strategies appear
// novel and replay them without a causal implementation change.
const responseShapeOld = live.replace(
  '            "runtime_response_salvage_v1",\n'
    + '            "media_response_shape_inference_v1",\n'
    + '            "terminal_transition_graph_v1",',
  '            "runtime_response_salvage_v1",\n'
    + '            "terminal_transition_graph_v1",',
);
assert.notEqual(
  material(responseShapeOld, "media_response_shape_inference_v1"),
  material(live, "media_response_shape_inference_v1"),
  "response-shape salvage behavior must refresh response-shape provenance",
);
for (const unaffected of [
  "runtime_response_salvage_v1",
  "player_media_extractor_v1",
  "document_request_contract_mining_v1",
  "route_transition_graph_v2",
]) {
  assert.equal(
    material(responseShapeOld, unaffected),
    material(live, unaffected),
    `response-shape-only behavior change must not resurrect ${unaffected}`,
  );
}
console.log("Brain response-shape fingerprint isolation passed");

console.log("Brain scoped implementation fingerprint contract passed");


// The adaptive generator is shared by many profiles. The scripted player
// request parser belongs to V2 and to the media-extraction session follow-up
// that composes V2; unrelated profiles must remain isolated.
const generator = fs.readFileSync("scripts/adaptive_runtime/runtime_recovery_generator.py", "utf8");
// A late role-labelled player bundle must refresh only the two strategies
// capable of fetching external scripts. Never turn 1,000 previously exhausted
// non-player strategies into "new implementations" through a dormant helper.
const roleRankStart = generator.indexOf("/* NIAKVIO_PLAYER_SCRIPT_ROLE_RANK_V1:");
const roleRankEnd = generator.indexOf("function externalPlayerScriptBootstrap(", roleRankStart);
assert(roleRankStart > 0 && roleRankEnd > roleRankStart);
const oldScriptSelection = generator.slice(0, roleRankStart)
  + String.raw`function externalScriptUrls(html,page){var source=s(html).slice(0,262144),out=[],seen={},re=/<script\b([^>]*)>/gi,m,scanned=0;while((m=re.exec(source))!==null&&scanned++<32&&out.length<4){var raw=htmlAttr(m[1],"src");if(!raw||raw.length>1024)continue;var u=abs(raw,page);if(!u||seen[u]||!externalScriptOwned(u,page))continue;seen[u]=1;out.push(u)}return out}
`
  + generator.slice(roleRankEnd);
for (const affected of [
  "external_player_script_request_bootstrap_v1",
  "player_response_continuation_v1",
]) {
  assert.notEqual(generatorMaterial(generator, affected),
    generatorMaterial(oldScriptSelection, affected),
    "real player script-rank mutation must refresh " + affected);
}
for (const unaffected of [
  "document_request_contract_mining_v2",
  "document_request_contract_mining_v3",
  "document_request_contract_mining_v6",
  "provider_session_bootstrap_replay_v1",
  "chain_terminal_extractor_v1",
  "player_media_extractor_v1",
  "runtime_response_salvage_v1",
  "route_transition_graph_v2",
  "media_response_shape_inference_v1",
]) {
  assert.equal(generatorMaterial(generator, unaffected),
    generatorMaterial(oldScriptSelection, unaffected),
    "unrelated negative-memory fingerprint wrongly refreshed for " + unaffected);
}
console.log("Brain player-script ranking ownership and historical negative-memory isolation passed");

const conditionalPreChange = generator
  .replace(
    "function jsStaticConditionalValues(expr,vars,depth,decls,source){",
    "function jsStaticConditionalValues(expr,vars,depth){",
  )
  .replace(
    'if(!value&&c.newStrategyId==="player_response_continuation_v1")value=jsStaticLiteralMember(branch,vars,decls,source);',
    "",
  )
  .replace(
    "jsStaticConditionalValues(branch,vars,depth+1,decls,source)",
    "jsStaticConditionalValues(branch,vars,depth+1)",
  )
  .replace(
    "jsStaticConditionalValues(rhs,vars,0,decls,source)",
    "jsStaticConditionalValues(rhs,vars,0)",
  );
assert.notEqual(conditionalPreChange, generator,
  "fixture must mutate the exact new compiler source, not a stale template");
assert.notEqual(generatorMaterial(generator, "player_response_continuation_v1"),
  generatorMaterial(conditionalPreChange, "player_response_continuation_v1"),
  "new conditional-member compiler must refresh the owning strategy fingerprint");
for (const unaffected of [
  "external_player_script_request_bootstrap_v1",
  "document_request_contract_mining_v2",
  "document_request_contract_mining_v3",
  "provider_session_bootstrap_replay_v1",
  "media_response_shape_inference_v1",
  "player_media_extractor_v1",
  "chain_terminal_extractor_v1",
]) {
  assert.equal(generatorMaterial(generator, unaffected),
    generatorMaterial(conditionalPreChange, unaffected),
    "conditional-member-only code must not resurrect sibling negative memory: " + unaffected);
}
console.log("Brain conditional-member sibling fingerprint isolation passed");

const literalArrayJoinNeedle = "function jsLiteralArrayJoin(expr,vars){";
const rhsFallbackNeedle = 'if(c.newStrategyId==="player_response_continuation_v1"){var member=jsStaticLiteralMember(raw,vars,decls,source);';
assert(generator.includes(rhsFallbackNeedle), "bounded same-origin RHS fallback absent");
const fallbackChanged = generator.replace(rhsFallbackNeedle, rhsFallbackNeedle.replace("var member=", "var member=/* changed resolver */"));
assert.notEqual(generatorMaterial(generator, "player_response_continuation_v1"),
  generatorMaterial(fallbackChanged, "player_response_continuation_v1"));
for (const unaffected of [
  "external_player_script_request_bootstrap_v1",
  "document_request_contract_mining_v2",
  "provider_session_bootstrap_replay_v1",
  "media_response_shape_inference_v1",
  "player_media_extractor_v1",
]) assert.equal(generatorMaterial(generator, unaffected), generatorMaterial(fallbackChanged, unaffected),
  "isolated continuation RHS fallback must not reopen negative memory for " + unaffected);
assert(generator.includes(literalArrayJoinNeedle), "bounded literal array-join compiler missing");
const joinedChanged = generator.replace(
  literalArrayJoinNeedle,
  "function jsLiteralArrayJoin(expr,vars){/* new tested static compiler implementation */",
);
assert.notEqual(
  generatorMaterial(generator, "player_response_continuation_v1"),
  generatorMaterial(joinedChanged, "player_response_continuation_v1"),
  "changing the exact continuation implementation must change its fingerprint",
);
for (const unaffected of [
  "external_player_script_request_bootstrap_v1",
  "document_request_contract_mining_v2",
  "provider_session_bootstrap_replay_v1",
  "media_response_shape_inference_v1",
  "player_media_extractor_v1",
]) {
  assert.equal(generatorMaterial(generator, unaffected), generatorMaterial(joinedChanged, unaffected),
    "isolated continuation parser must not reopen negative memory for " + unaffected);
}
assert(!generatorMaterial(generator, "external_player_script_request_bootstrap_v1").includes(literalArrayJoinNeedle));
assert(generatorMaterial(generator, "player_response_continuation_v1").includes(literalArrayJoinNeedle));
// A continuation-only alias compiler must not reset previously exhausted
// sibling strategy fingerprints just because a fifth source argument was added.
assert(generator.includes("function jsStaticLiteralMember(expr,vars,decls,source){"));
const memberVariant = generator.replace(
  "function jsStaticLiteralMember(expr,vars,decls,source){",
  "function jsStaticLiteralMember(expr,vars,decls,source){/* alias-v2 */",
);
assert.notEqual(generatorMaterial(generator, "player_response_continuation_v1"),
  generatorMaterial(memberVariant, "player_response_continuation_v1"));
// The live generator now has a sixth pageHtml argument for DOM discovery.
// Removing only the continuation-owned 'source' argument must affect that
// implementation, while retaining the shared HTML argument on every sibling.
const oldSourceArg = generator
  .replaceAll("jsStaticUrlCandidates(urlExpr,vars,decls,page,source,documentHtml||html)",
              "jsStaticUrlCandidates(urlExpr,vars,decls,page,documentHtml||html)")
  .replace("function jsStaticUrlCandidates(expr,vars,decls,page,source,pageHtml){",
           "function jsStaticUrlCandidates(expr,vars,decls,page,pageHtml){");
assert.notEqual(oldSourceArg, generator, "source-argument diagnostic must modify executable generator bytes");
for (const sibling of [
  "external_player_script_request_bootstrap_v1",
  "document_request_contract_mining_v2",
  "document_request_contract_mining_v3",
  "provider_session_bootstrap_replay_v1",
  "player_media_extractor_v1",
]) {
  assert.equal(generatorMaterial(generator, sibling), generatorMaterial(memberVariant, sibling),
    `continuation-only helper leaked into ${sibling} fingerprint`);
  assert.equal(generatorMaterial(generator, sibling), generatorMaterial(oldSourceArg, sibling),
    `continuation-only source parameter leaked into ${sibling} fingerprint`);
}
assert.notEqual(generatorMaterial(generator, "player_response_continuation_v1"),
  generatorMaterial(oldSourceArg, "player_response_continuation_v1"));
for (const sibling of [
  "external_player_script_request_bootstrap_v1",
  "document_request_contract_mining_v2",
  "document_request_contract_mining_v3",
  "provider_session_bootstrap_replay_v1",
]) {
  const historicalMaterial = generatorMaterial(generator, sibling);
  assert(historicalMaterial.includes(
    "function jsStaticUrlCandidates(expr,vars,decls,page,source,pageHtml){",
  ), "the existing six-argument sibling fingerprint must not be rehashed");
  assert(historicalMaterial.includes(
    "jsStaticUrlCandidates(urlExpr,vars,decls,page,source,documentHtml||html)",
  ), "the existing shared pageHtml parser must remain in sibling provenance");
}

assert(!generatorMaterial(generator, "external_player_script_request_bootstrap_v1")
  .includes("function jsStaticLiteralMember("));
// Relocating the same helper into the strategy-owned marker must keep the
// continuation's *own* exact implementation fingerprint stable too.
const marker = "/* NIAKVIO_PLAYER_RESPONSE_CONTINUATION_START */\n";
const firstMarker = generator.indexOf(marker);
assert(firstMarker >= 0);
const helperStart = firstMarker + marker.length;
assert(generator.slice(helperStart).startsWith("function jsStaticLiteralMember("));
const helperEnd = generator.indexOf("function jsLiteralArrayJoin(", helperStart);
assert(helperEnd > helperStart);
const memberHelper = generator.slice(helperStart, helperEnd);
const preRelocation = generator.slice(0, helperStart) + generator.slice(helperEnd);
const insertBefore = preRelocation.indexOf("function jsStaticUrlCandidates(");
const oldLocationGenerator = preRelocation.slice(0, insertBefore)
  + memberHelper + preRelocation.slice(insertBefore);
assert.equal(
  generatorMaterial(generator, "player_response_continuation_v1"),
  generatorMaterial(oldLocationGenerator, "player_response_continuation_v1"),
  "Moving identical continuation helper must not make its failed bytes fresh",
);
console.log("Brain continuation member-alias fingerprint isolation passed");
console.log("Brain player static array-join fingerprint isolation passed");
assert(generator.includes("function bootstrapMediaIntent("));
assert(generator.includes('"scriptedRequestMining": bool(cfg.get("scripted_request_mining", False))'));
const generatorChanged = generator.replace(
  "function bootstrapMediaIntent(url,body){",
  "function bootstrapMediaIntent(url,body){/* fingerprint-test-v2-change */",
);
assert.notEqual(
  generatorMaterial(generator, "document_request_contract_mining_v2"),
  generatorMaterial(generatorChanged, "document_request_contract_mining_v2"),
  "scripted request-contract V2 implementation change must refresh V2",
);
assert.notEqual(
  generatorMaterial(generator, "provider_session_bootstrap_replay_v1"),
  generatorMaterial(generatorChanged, "provider_session_bootstrap_replay_v1"),
  "scripted request parser change must refresh composed session-bootstrap provenance",
);
for (const existing of [
  "document_request_contract_mining_v1",
  "player_media_extractor_v1",
  "runtime_response_salvage_v1",
  "catalogue_inline_token_resolver_v2",
]) {
  assert.equal(
    generatorMaterial(generator, existing),
    generatorMaterial(generatorChanged, existing),
    `V2-only generator change must not resurrect ${existing}`,
  );
}
assert(!generatorMaterial(generator, "document_request_contract_mining_v1").includes("function bootstrapMediaIntent("));
assert(generatorMaterial(generator, "document_request_contract_mining_v2").includes("function bootstrapMediaIntent("));
assert(generatorMaterial(generator, "document_request_contract_mining_v3").includes("function bootstrapMediaIntent("));
assert.notEqual(
  generatorMaterial(generator, "document_request_contract_mining_v3"),
  generatorMaterial(generatorChanged, "document_request_contract_mining_v3"),
  "generated document-request children must fingerprint inherited scripted request primitives",
);
assert(generatorMaterial(generator, "provider_session_bootstrap_replay_v1").includes("function bootstrapMediaIntent("));
function withoutResponseShapeCorrelation(input) {
  const startMarker = "/* NIAKVIO_RESPONSE_SHAPE_IDENTITY_CORRELATION_START */";
  const endMarker = "/* NIAKVIO_RESPONSE_SHAPE_IDENTITY_CORRELATION_END */";
  let out = input;
  while (true) {
    const start = out.indexOf(startMarker);
    if (start < 0) break;
    const end = out.indexOf(endMarker, start + startMarker.length);
    assert(end >= 0, "unterminated response-shape correlation marker");
    out = out.slice(0, start) + out.slice(end + endMarker.length);
  }
  return out
    .replace("\n\nfunction jsonUrls(", "\nfunction jsonUrls(")
    .replace("rows=[];\n\nif(body&&typeof body", "rows=[];if(body&&typeof body");
}
const responseShapeGeneratorOld = withoutResponseShapeCorrelation(generator);
assert.notEqual(
  generatorMaterial(responseShapeGeneratorOld, "media_response_shape_inference_v1"),
  generatorMaterial(generator, "media_response_shape_inference_v1"),
  "response-shape identity correlation must refresh response-shape provenance",
);
for (const unaffected of [
  "runtime_response_salvage_v1",
  "player_media_extractor_v1",
  "document_request_contract_mining_v1",
  "document_request_contract_mining_v2",
  "provider_session_bootstrap_replay_v1",
]) {
  assert.equal(
    generatorMaterial(responseShapeGeneratorOld, unaffected),
    generatorMaterial(generator, unaffected),
    `initial response-shape feature must not resurrect ${unaffected}`,
  );
}
const responseShapeGeneratorChanged = generator.replace(
  "function responseIdentityScope(value,m,q,depth){",
  "function responseIdentityScope(value,m,q,depth){/* response-shape-correlation-change */",
);
assert.notEqual(
  generatorMaterial(generator, "media_response_shape_inference_v1"),
  generatorMaterial(responseShapeGeneratorChanged, "media_response_shape_inference_v1"),
);
for (const unaffected of ["runtime_response_salvage_v1","document_request_contract_mining_v2"]) {
  assert.equal(generatorMaterial(generator, unaffected), generatorMaterial(responseShapeGeneratorChanged, unaffected));
}
console.log("Brain response-shape generator fingerprint isolation passed");

const memberClientNeedle = String.raw`var member=/\b([A-Za-z_$][A-Za-z0-9_$]*)\s*\.\s*(get|post)\s*\(/gi;`;
assert(generator.includes(memberClientNeedle), "member-client parser bytes must exist in generator source");
const memberClientChanged = generator.replace(
  memberClientNeedle,
  memberClientNeedle + "/* member-client-change */",
);
assert.notEqual(memberClientChanged, generator, "member-client fixture must mutate current parser bytes");
for (const affected of ["document_request_contract_mining_v2","document_request_contract_mining_v3","provider_session_bootstrap_replay_v1","external_player_script_request_bootstrap_v1","player_response_continuation_v1"]) {
  assert.notEqual(generatorMaterial(generator, affected), generatorMaterial(memberClientChanged, affected), `shared member-client parser change must refresh ${affected}`);
}
for (const unaffected of ["document_request_contract_mining_v1","player_media_extractor_v1","runtime_response_salvage_v1"]) {
  assert.equal(generatorMaterial(generator, unaffected), generatorMaterial(memberClientChanged, unaffected), `shared scripted parser change must not refresh ${unaffected}`);
}
console.log("Brain scripted request-contract V2 fingerprint isolation passed");

const conditionalUrlNeedle = "function jsStaticUrlCandidates(expr,vars,decls,page,source,pageHtml){";
assert(generator.includes(conditionalUrlNeedle), "bounded conditional URL compiler missing from generator");
const conditionalUrlChanged = generator.replace(
  conditionalUrlNeedle,
  "function jsStaticUrlCandidates(expr,vars,decls,page,source){/* conditional-url-change */",
);
assert.notEqual(conditionalUrlChanged, generator);
for (const affected of ["document_request_contract_mining_v2","document_request_contract_mining_v3","provider_session_bootstrap_replay_v1","external_player_script_request_bootstrap_v1","player_response_continuation_v1"]) {
  assert.notEqual(generatorMaterial(generator, affected), generatorMaterial(conditionalUrlChanged, affected), `conditional URL compiler change must refresh ${affected}`);
}
for (const unaffected of ["document_request_contract_mining_v1","player_media_extractor_v1","runtime_response_salvage_v1"]) {
  assert.equal(generatorMaterial(generator, unaffected), generatorMaterial(conditionalUrlChanged, unaffected), `conditional URL compiler must not refresh ${unaffected}`);
}
console.log("Brain bounded conditional URL compiler fingerprint isolation passed");



const commaDeclaratorNeedle = "function jsStaticDeclarationRows(text){";
assert(generator.includes(commaDeclaratorNeedle), "bounded comma-declarator collector missing from generator");
const commaDeclaratorChanged = generator.replace(
  commaDeclaratorNeedle,
  "function jsStaticDeclarationRows(text){/* comma-declarator-change */",
);
assert.notEqual(commaDeclaratorChanged, generator);
for (const affected of ["document_request_contract_mining_v2","document_request_contract_mining_v3","provider_session_bootstrap_replay_v1","external_player_script_request_bootstrap_v1","player_response_continuation_v1"]) {
  assert.notEqual(generatorMaterial(generator, affected), generatorMaterial(commaDeclaratorChanged, affected), `static declaration collector change must refresh ${affected}`);
}
for (const unaffected of ["document_request_contract_mining_v1","player_media_extractor_v1","runtime_response_salvage_v1"]) {
  assert.equal(generatorMaterial(generator, unaffected), generatorMaterial(commaDeclaratorChanged, unaffected), `static declaration collector must not refresh ${unaffected}`);
}
console.log("Brain minified comma-declarator fingerprint isolation passed");


const liveV2Runtime = fs.readFileSync("scripts/adaptive_runtime/runtime_repair.py", "utf8");
assert(liveV2Runtime.includes('session_bootstrap_media_followup = ('));
assert(liveV2Runtime.includes('new_strategy_id == "document_request_contract_mining_v2"'));
assert(!material(liveV2Runtime, "document_request_contract_mining_v1").includes("session_bootstrap_media_followup ="));
assert(material(liveV2Runtime, "document_request_contract_mining_v2").includes("scripted_request_mining ="));
assert(material(liveV2Runtime, "document_request_contract_mining_v3").includes("scripted_request_mining ="));
assert(material(liveV2Runtime, "provider_session_bootstrap_replay_v1").includes("session_bootstrap_media_followup"));
const liveV2RuntimeChanged = liveV2Runtime.replace(
  'or generated_document_request\n        or session_bootstrap_media_followup',
  'or generated_document_request /* composed-document-request-change */\n        or session_bootstrap_media_followup',
);
assert.notEqual(liveV2RuntimeChanged, liveV2Runtime, "fingerprint fixture must mutate current composition bytes");
assert.equal(
  material(liveV2Runtime, "document_request_contract_mining_v1"),
  material(liveV2RuntimeChanged, "document_request_contract_mining_v1"),
  "document request-contract V2 runtime flags must not reset V1",
);
assert.notEqual(
  material(liveV2Runtime, "document_request_contract_mining_v2"),
  material(liveV2RuntimeChanged, "document_request_contract_mining_v2"),
  "V2 runtime change must refresh V2 provenance",
);
assert.notEqual(
  material(liveV2Runtime, "document_request_contract_mining_v3"),
  material(liveV2RuntimeChanged, "document_request_contract_mining_v3"),
  "generated document-request children must inherit V2 runtime provenance",
);
assert.notEqual(
  material(liveV2Runtime, "provider_session_bootstrap_replay_v1"),
  material(liveV2RuntimeChanged, "provider_session_bootstrap_replay_v1"),
  "composed session-bootstrap runtime change must refresh its provenance",
);
console.log("Brain scripted request-contract/session runtime fingerprint isolation passed");


const resolverCompositionChanged = liveV2Runtime.replace(
  'working_data, resolver_records = _apply_inline_token_resolver_contract(\n            parent_data, resolver_contract\n        )',
  'working_data, resolver_records = _apply_inline_token_resolver_contract(\n            parent_data, resolver_contract\n        ) /* resolver-composition-change */',
);
for (const unaffected of [
  "document_request_contract_mining_v1",
  "player_media_extractor_v1",
  "runtime_response_salvage_v1",
  "catalogue_inline_token_resolver_v2",
]) {
  assert.equal(
    material(liveV2Runtime, unaffected),
    material(resolverCompositionChanged, unaffected),
    `resolver composition must not resurrect ${unaffected}`,
  );
}
for (const composed of [
  "document_request_contract_mining_v2",
  "provider_session_bootstrap_replay_v1",
]) {
  assert.notEqual(
    material(liveV2Runtime, composed),
    material(resolverCompositionChanged, composed),
    `resolver composition must refresh ${composed}`,
  );
}
console.log("Brain resolver composition fingerprint isolation passed");


// The Learning persistence layer must never carry a hand-maintained copy of
// installed Brain strategies. The Brain registry is authoritative, the adaptive
// executor must contain every installed profile, and Learning derives the same
// set at runtime.
const brainRuntime = fs.readFileSync("scripts/brain_repair_runtime.py", "utf8");
const adaptiveRuntime = fs.readFileSync("scripts/adaptive_runtime/runtime_repair.py", "utf8");
const brainProfiles = postExhaustionStrategyProfiles(brainRuntime);
const adaptiveProfiles = postExhaustionStrategyProfiles(adaptiveRuntime);
assert(brainProfiles.size > 0, "Brain strategy registry must be readable");
assert(brainProfiles.has("catalogue_inline_token_resolver_v2"),
  "promoted resolver V2 missing from authoritative Brain registry");
for (const profile of brainProfiles) {
  assert(adaptiveProfiles.has(profile),
    `adaptive runtime missing installed Brain strategy ${profile}`);
}
const learningLab = fs.readFileSync("engine_v2/scripts/learning-lab.mjs", "utf8");
assert(learningLab.includes("postExhaustionStrategyProfiles("),
  "Learning must derive installed strategies from the authoritative registry");
assert(!learningLab.includes("const POST_EXHAUSTION_STRATEGY_PROFILES = new Set(["),
  "Learning must not reintroduce a duplicated installed-strategy registry");
assert(
  learningLab.indexOf("const root = path.resolve(")
    < learningLab.indexOf("postExhaustionStrategyProfiles("),
  "Learning root must be initialized before registry lookup",
);
console.log("Brain installed strategy registry synchronization contract passed");

// External script fetch must not refresh historical V2/V3/session fingerprints.
assert(generator.includes("async function externalPlayerScriptBootstrap("));
const externalOld=generator.replace("function externalScriptUrls(","function externalScriptUrls(/*test*/");
assert.notEqual(generatorMaterial(generator,"external_player_script_request_bootstrap_v1"),
  generatorMaterial(externalOld,"external_player_script_request_bootstrap_v1"));
for(const older of ["document_request_contract_mining_v2","document_request_contract_mining_v3","provider_session_bootstrap_replay_v1"]){
  assert(!generatorMaterial(generator,older).includes("async function externalPlayerScriptBootstrap("));
  assert.equal(generatorMaterial(generator,older),generatorMaterial(externalOld,older));
}
const runtimeWithoutExternal=liveV2Runtime.replaceAll(
 '        or new_strategy_id == "external_player_script_request_bootstrap_v1"\n',"");
for(const older of ["document_request_contract_mining_v2","document_request_contract_mining_v3","provider_session_bootstrap_replay_v1"]){
 assert.equal(material(liveV2Runtime,older),material(runtimeWithoutExternal,older));
}
assert.notEqual(material(liveV2Runtime,"external_player_script_request_bootstrap_v1"),
 material(runtimeWithoutExternal,"external_player_script_request_bootstrap_v1"));

console.log("Brain external player-script fingerprint isolation passed");

// Continuation-only causal diagnostics must refresh only the continuation
// implementation fingerprint. They are diagnostic bytes, not a reason to
// resurrect unrelated exhausted strategies.
assert(generator.includes("function brainCausal("));
assert(generatorMaterial(generator,"player_response_continuation_v1").includes("function brainCausal("));
for(const older of ["external_player_script_request_bootstrap_v1","document_request_contract_mining_v2","provider_session_bootstrap_replay_v1"]){
  assert(!generatorMaterial(generator,older).includes("function brainCausal("));
}
const continuationTraceChanged=generator.replace(
  "function brainCausal(k){",
  "function brainCausal(k){/* continuation-trace-change */",
);
assert.notEqual(
  generatorMaterial(generator,"player_response_continuation_v1"),
  generatorMaterial(continuationTraceChanged,"player_response_continuation_v1"),
);
for(const older of ["external_player_script_request_bootstrap_v1","document_request_contract_mining_v2","provider_session_bootstrap_replay_v1"]){
  assert.equal(generatorMaterial(generator,older),generatorMaterial(continuationTraceChanged,older));
}
assert(generator.includes("async function continuationExternalPlayerScriptBootstrap("));
assert(generator.includes("function continuationBootstrapDiagnostics("));
assert(generatorMaterial(generator,"player_response_continuation_v1").includes("continuation_external_fetch_accepted"));
assert(!generatorMaterial(generator,"external_player_script_request_bootstrap_v1").includes("continuationExternalPlayerScriptBootstrap"));
assert(generator.includes("function continuationUrlRejected("));
assert(generator.includes("function continuationIdentifierBinding("));
assert(generator.includes("function continuationIntentRejected("));
const continuationUrlShapePrefix = "continuation_external_url_identifier_rhs_";
assert(generator.includes(continuationUrlShapePrefix), "continuation URL-shape diagnostic prefix must exist in generator source");
const continuationExternalTraceChanged=generator.replace(continuationUrlShapePrefix,continuationUrlShapePrefix+"test_");
assert.notEqual(continuationExternalTraceChanged, generator, "continuation URL-shape diagnostic fixture must mutate current generator bytes");
assert.notEqual(generatorMaterial(generator,"player_response_continuation_v1"),generatorMaterial(continuationExternalTraceChanged,"player_response_continuation_v1"));
assert.equal(generatorMaterial(generator,"external_player_script_request_bootstrap_v1"),generatorMaterial(continuationExternalTraceChanged,"external_player_script_request_bootstrap_v1"));
const continuationIntentTraceChanged=generator.replace(
  "continuation_external_intent_player_path_rejected",
  "continuation_external_intent_player_path_rejected_test",
);
assert.notEqual(continuationIntentTraceChanged, generator);
assert.notEqual(generatorMaterial(generator,"player_response_continuation_v1"),generatorMaterial(continuationIntentTraceChanged,"player_response_continuation_v1"));
for(const older of ["external_player_script_request_bootstrap_v1","document_request_contract_mining_v2","provider_session_bootstrap_replay_v1"]){
  assert.equal(generatorMaterial(generator,older),generatorMaterial(continuationIntentTraceChanged,older));
}
const continuationRowOutcomeTraceChanged=generator.replace(
  "continuation_external_row_response_403",
  "continuation_external_row_response_403_test",
);
assert.notEqual(continuationRowOutcomeTraceChanged,generator);
assert.notEqual(generatorMaterial(generator,"player_response_continuation_v1"),generatorMaterial(continuationRowOutcomeTraceChanged,"player_response_continuation_v1"));
for(const older of ["external_player_script_request_bootstrap_v1","document_request_contract_mining_v2","provider_session_bootstrap_replay_v1"]){
  assert.equal(generatorMaterial(generator,older),generatorMaterial(continuationRowOutcomeTraceChanged,older));
}
console.log("Brain continuation diagnostic fingerprint isolation passed");
