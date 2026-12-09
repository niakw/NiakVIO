/** Scoped implementation provenance for Brain Repair strategy Bloc.
 * Adding a new sibling profile must NEVER make exhausted older profiles
 * look fresh. Common code still participates in every fingerprint.
 */
export function profileRuntimeFingerprintMaterial(source, profile) {
  const original = String(source || "").replace(/\r\n/g, "\n");
  const wanted = String(profile || "").trim().toLowerCase();
  const keepsResponseShapeSalvage = wanted === "media_response_shape_inference_v1";
  const documentRequestVersion = /^document_request_contract_mining_v([0-9]+)$/.exec(wanted);
  const generatedDocumentRequest = Boolean(
    documentRequestVersion && Number(documentRequestVersion[1]) >= 3,
  );
  const keepsScriptedRequestComposition = generatedDocumentRequest || new Set([
    "document_request_contract_mining_v2",
    "provider_session_bootstrap_replay_v1",
    "external_player_script_request_bootstrap_v1",
    "player_response_continuation_v1",
  ]).has(wanted);
  let raw = original;
  if (wanted !== "external_player_script_request_bootstrap_v1") {
    raw = raw.replaceAll('        or new_strategy_id == "external_player_script_request_bootstrap_v1"\n', "");
  }
  if (wanted !== "player_response_continuation_v1") {
    raw = raw.replaceAll('        or new_strategy_id == "player_response_continuation_v1"\n', "");
  }
  if (!keepsResponseShapeSalvage) {
    // The response-shape profile now enables an existing shared runtime
    // response-salvage capability. That behavior change belongs only to this
    // profile; removing its membership line keeps unrelated strategy
    // fingerprints stable instead of resurrecting exhausted hypotheses.
    raw = raw.replace(
      '            "runtime_response_salvage_v1",\n'
        + '            "media_response_shape_inference_v1",\n'
        + '            "terminal_transition_graph_v1",',
      '            "runtime_response_salvage_v1",\n'
        + '            "terminal_transition_graph_v1",',
    );
  }
  if (!keepsScriptedRequestComposition) {
    const lines = raw.split("\n");
    const compositionStart = lines.indexOf("    session_bootstrap_media_followup = (");
    const compositionEnd = lines.findIndex(
      (line, index) => index > compositionStart && line.startsWith("    session_bootstrap = "),
    );
    if (compositionStart >= 0 && compositionEnd > compositionStart) {
      lines.splice(
        compositionStart,
        compositionEnd - compositionStart,
        '    document_request_mining = new_strategy_id == "document_request_contract_mining_v1" or llm_experiment.get("documentRequestMining") is True',
      );
    }
    raw = lines.join("\n").replace(
      /^        "scripted_request_mining":\s*scripted_request_mining,\n/m,
      "",
    );
  }
  if (!keepsScriptedRequestComposition) {
    const lines = raw.split("\n");
    const resolverStart = lines.indexOf(
      "    resolver_records: list[dict[str, Any]] = []",
    );
    const resolverEnd = lines.findIndex(
      (line, index) => index > resolverStart
        && line === "    native_source = _strip_generated_adaptive_wrapper(source_text)",
    );
    if (resolverStart >= 0 && resolverEnd > resolverStart) {
      lines.splice(
        resolverStart,
        resolverEnd - resolverStart,
        "    if resolver_contract:",
        "        return _apply_inline_token_resolver_contract(parent_data, resolver_contract)",
      );
    }

    const adaptiveStart = lines.indexOf("    adaptive_record = {");
    const adaptiveEnd = lines.findIndex(
      (line, index) => index > adaptiveStart
        && line === "    return patched, [*resolver_records, adaptive_record]",
    );
    if (adaptiveStart >= 0 && adaptiveEnd > adaptiveStart) {
      lines.splice(
        adaptiveStart,
        adaptiveEnd - adaptiveStart + 1,
        "    return patched, [{",
        '        "type": "patch_profile",',
        '        "profile": profile_name,',
        '        "strategy": expected or "adaptive_runtime_recovery",',
        '        "engine": "adaptive_runtime_recovery",',
        '        "phase": "runtime",',
        '        "revision": 5,',
        '        "options": options,',
        "    }]",
      );
    }
    raw = lines.join("\n");
  }
  const registryStart = raw.indexOf("POST_EXHAUSTION_STRATEGY_PROFILES = {");
  const registryEnd = registryStart < 0 ? -1 : raw.indexOf("\n}", registryStart);
  const trimmed = registryStart >= 0 && registryEnd >= 0
    ? raw.slice(0, registryStart)
      + "POST_EXHAUSTION_STRATEGY_PROFILES = {<selector-registry>}"
      + raw.slice(registryEnd + 2)
    : raw;
  const lines = trimmed.split("\n");
  const guard = /^    (?:if|elif) new_strategy_id == "([a-z][a-z0-9_]*)":\s*$/;
  const first = lines.findIndex((line) => guard.test(line));
  if (first < 0) return `common:${trimmed}\nprofile:${wanted}\nbranch:missing`;
  let end = -1;
  for (let i = first + 1; i < lines.length; i += 1) {
    // A new 4-space statement after the selector chain returns to common
    // runtime code. Nested 8+-space statements belong to the selected branch.
    if (/^    [^\s#]/.test(lines[i]) && !guard.test(lines[i])) {
      end = i;
      break;
    }
  }
  if (end < 0) end = lines.length;
  const common = [...lines.slice(0, first), ...lines.slice(end)].join("\n");
  const selected = [];
  let within = false;
  let owns = false;
  for (let i = first; i < end; i += 1) {
    const line = lines[i];
    const match = guard.exec(line);
    if (match) {
      within = true;
      owns = match[1] === wanted;
      if (owns) selected.push('    if new_strategy_id == "<selected>":');
    } else if (within && owns) {
      selected.push(line);
    }
  }
  return `common:${common}\nprofile:${wanted}\nbranch:${selected.length ? selected.join("\n") : "missing"}`;
}


/**
 * Read the installed post-exhaustion strategy registry from the Python Brain
 * runtime. This is intentionally parser-only: the Python registry remains the
 * authority, while Node consumers derive their view instead of duplicating it.
 */
export function postExhaustionStrategyProfiles(source) {
  const raw = String(source || "").replace(/\r\n/g, "\n");
  const marker = "POST_EXHAUSTION_STRATEGY_PROFILES = {";
  const start = raw.indexOf(marker);
  const end = start < 0 ? -1 : raw.indexOf("\n}", start);
  if (start < 0 || end < 0) return new Set();
  const block = raw.slice(start + marker.length, end);
  const profiles = new Set();
  for (const match of block.matchAll(/^\s*"([a-z][a-z0-9_]*_v[0-9]+)",\s*$/gm)) {
    profiles.add(match[1]);
  }
  return profiles;
}


/**
 * Keep scripted request-contract V2 provenance isolated from older adaptive
 * profiles. The V2 parser lives in the shared generator for byte reuse, but
 * dormant V2 code must not make unrelated executed/not-generated strategies
 * appear fresh.
 */
export function profileGeneratorFingerprintMaterial(source, profile) {
  const raw = String(source || "").replace(/\r\n/g, "\n");
  const wanted = String(profile || "").trim().toLowerCase();
  let scoped = raw;
  // A bounded DOM script-ranking improvement changes ONLY the two profiles
  // that fetch external player JS. Other scripted-request strategies do not
  // call externalScriptUrls(), so their exhausted implementation memory must
  // not be invalidated by new, dormant helper bytes.
  if (wanted !== "external_player_script_request_bootstrap_v1"
      && wanted !== "player_response_continuation_v1") {
    const rankBegin = "/* NIAKVIO_PLAYER_SCRIPT_ROLE_RANK_V1:";
    const rankStart = scoped.indexOf(rankBegin);
    if (rankStart >= 0) {
      const next = scoped.indexOf("function externalPlayerScriptBootstrap(", rankStart);
      if (next < 0) throw new Error("ranked external player-script helper is unterminated");
      const legacy = String.raw`function externalScriptUrls(html,page){var source=s(html).slice(0,262144),out=[],seen={},re=/<script\b([^>]*)>/gi,m,scanned=0;while((m=re.exec(source))!==null&&scanned++<32&&out.length<4){var raw=htmlAttr(m[1],"src");if(!raw||raw.length>1024)continue;var u=abs(raw,page);if(!u||seen[u]||!externalScriptOwned(u,page))continue;seen[u]=1;out.push(u)}return out}
`;
      scoped = scoped.slice(0, rankStart) + legacy + scoped.slice(next);
    }
  }
  if (wanted !== "external_player_script_request_bootstrap_v1"
      && wanted !== "player_response_continuation_v1") {
    const begin = "/* NIAKVIO_EXTERNAL_PLAYER_SCRIPT_START */";
    const end = "/* NIAKVIO_EXTERNAL_PLAYER_SCRIPT_END */";
    while (true) {
      const start = scoped.indexOf(begin);
      if (start < 0) break;
      const finish = scoped.indexOf(end, start + begin.length);
      if (finish < 0) throw new Error("unterminated external player-script implementation marker");
      const following = scoped[finish + end.length] === "\n" ? 1 : 0;
      scoped = scoped.slice(0, start) + scoped.slice(finish + end.length + following);
    }
    scoped = scoped.replace(
      'redirect:c.newStrategyId==="external_player_script_request_bootstrap_v1"?"manual":"follow"',
      'redirect:"follow"',
    );
  }
  if (wanted !== "player_response_continuation_v1") {
    const begin = "/* NIAKVIO_PLAYER_RESPONSE_CONTINUATION_START */";
    const end = "/* NIAKVIO_PLAYER_RESPONSE_CONTINUATION_END */";
    while (true) {
      const start = scoped.indexOf(begin);
      if (start < 0) break;
      const finish = scoped.indexOf(end, start + begin.length);
      if (finish < 0) throw new Error("unterminated response-continuation Bloc marker");
      const following = scoped[finish + end.length] === "\n" ? 1 : 0;
      scoped = scoped.slice(0, start) + scoped.slice(finish + end.length + following);
    }
    // The safe literal-array join parser belongs only to continuation.
    // Other scripted strategies must retain their exact prior fingerprints.
    scoped = scoped.replace(
      'if(c.newStrategyId==="player_response_continuation_v1"){var joined=jsLiteralArrayJoin(expr,vars);if(joined)return joined}',
      "",
    );
    // Structural marker isolates future RHS compiler revisions as well as
    // this exact implementation: different continuation bytes must never
    // invalidate unrelated providers' already-executed strategy memory.
    const rhsBegin = "/* NIAKVIO_PLAYER_RESPONSE_LITERAL_RHS_START */";
    const rhsEnd = "/* NIAKVIO_PLAYER_RESPONSE_LITERAL_RHS_END */";
    const rhsStart = scoped.indexOf(rhsBegin);
    if (rhsStart >= 0) {
      const rhsFinish = scoped.indexOf(rhsEnd, rhsStart + rhsBegin.length);
      if (rhsFinish < 0) throw new Error("unterminated continuation literal RHS scope");
      scoped = scoped.slice(0, rhsStart) + scoped.slice(rhsFinish + rhsEnd.length);
    } else {
      scoped = scoped.replace('if(c.newStrategyId==="player_response_continuation_v1"){var joined=jsLiteralArrayJoin(rhs,vars);if(joined){var resolved=jsStaticUrl(JSON.stringify(joined),vars,page);if(resolved)return[resolved]}}', "");
    }
  }
  if (wanted === "player_response_continuation_v1") {
    // Moving a function declaration inside its strategy-only marker is not a
    // new executable implementation. Canonicalize it to its original place
    // so an already-executed no-op still matches its exact prior fingerprint.
    const marker = "/* NIAKVIO_PLAYER_RESPONSE_CONTINUATION_START */\n";
    const start = scoped.indexOf(marker);
    const helperStart = start < 0 ? -1 : scoped.indexOf(
      "function jsStaticLiteralMember(", start + marker.length,
    );
    const helperEnd = helperStart < 0 ? -1 : scoped.indexOf(
      "function jsLiteralArrayJoin(", helperStart,
    );
    if (helperStart === start + marker.length && helperEnd > helperStart) {
      const movedHelper = scoped.slice(helperStart, helperEnd);
      scoped = scoped.slice(0, helperStart) + scoped.slice(helperEnd);
      const oldPosition = scoped.indexOf("function jsStaticUrlCandidates(");
      if (oldPosition < 0) throw new Error("continuation static URL compiler missing");
      scoped = scoped.slice(0, oldPosition) + movedHelper + scoped.slice(oldPosition);
    }
  }
  if (wanted !== "player_response_continuation_v1") {
    // The bounded ternary literal-member addition changes only continuation.
    // These shared helper bytes are executed by many previously exhausted
    // siblings, but the new branch is guarded by the continuation strategy.
    // Restore exact historical fingerprint material for those siblings so
    // negative memory does not incorrectly reset across the provider cohort.
    scoped = scoped
      .replace(
        "function jsStaticConditionalValues(expr,vars,depth,decls,source){",
        "function jsStaticConditionalValues(expr,vars,depth){",
      )
      .replace(
        'if(!value&&c.newStrategyId==="player_response_continuation_v1")value=jsStaticLiteralMember(branch,vars,decls,source);',
        "",
      )
      .replaceAll(
        "jsStaticConditionalValues(branch,vars,depth+1,decls,source)",
        "jsStaticConditionalValues(branch,vars,depth+1)",
      )
      .replaceAll(
        "jsStaticConditionalValues(rhs,vars,0,decls,source)",
        "jsStaticConditionalValues(rhs,vars,0)",
      );
    // The added source context is only used by the continuation-specific RHS.
    // Normalize it for historical sibling fingerprints; do not make unchanged
    // external bootstrap and document-mining implementations look new.
    scoped = scoped
      // Preserve the EXACT old six-argument material on unchanged scripted
      // siblings. Normalizing the *current* source argument away would create
      // a brand-new fingerprint and wrongly replay every exhausted sibling.
      // Canonicalize only a hypothetical continuation-only source removal
      // back to the existing baseline; never erase shared pageHtml behavior.
      .replace(
        "function jsStaticUrlCandidates(expr,vars,decls,page,pageHtml){",
        "function jsStaticUrlCandidates(expr,vars,decls,page,source,pageHtml){",
      )
      .replaceAll(
        "jsStaticUrlCandidates(urlExpr,vars,decls,page,documentHtml||html)",
        "jsStaticUrlCandidates(urlExpr,vars,decls,page,source,documentHtml||html)",
      )
      // Keep the original legacy-five-argument normalization intact for
      // historical source snapshots with that older callable shape.
      .replace(
        "function jsStaticUrlCandidates(expr,vars,decls,page,source){",
        "function jsStaticUrlCandidates(expr,vars,decls,page){",
      )
      .replaceAll(
        "jsStaticUrlCandidates(urlExpr,vars,decls,page,source)",
        "jsStaticUrlCandidates(urlExpr,vars,decls,page)",
      );
  }
  if (wanted !== "media_response_shape_inference_v1") {
    const startMarker = "/* NIAKVIO_RESPONSE_SHAPE_IDENTITY_CORRELATION_START */";
    const endMarker = "/* NIAKVIO_RESPONSE_SHAPE_IDENTITY_CORRELATION_END */";
    while (true) {
      const start = scoped.indexOf(startMarker);
      if (start < 0) break;
      const end = scoped.indexOf(endMarker, start + startMarker.length);
      if (end < 0) break;
      scoped = scoped.slice(0, start) + scoped.slice(end + endMarker.length);
    }
    scoped = scoped
      .replace("\n\nfunction jsonUrls(", "\nfunction jsonUrls(")
      .replace("rows=[];\n\nif(body&&typeof body", "rows=[];if(body&&typeof body");
  }
  const documentRequestVersion = /^document_request_contract_mining_v([0-9]+)$/.exec(wanted);
  const generatedDocumentRequest = Boolean(
    documentRequestVersion && Number(documentRequestVersion[1]) >= 3,
  );
  if (
    generatedDocumentRequest
    || ["document_request_contract_mining_v2", "provider_session_bootstrap_replay_v1",
        "external_player_script_request_bootstrap_v1",
        "player_response_continuation_v1"].includes(wanted)
  ) return scoped;

  let trimmed = scoped.replace(
    /^\s*"scriptedRequestMining": bool\(cfg\.get\("scripted_request_mining", False\)\),\n/m,
    "",
  );

  const helperStart = trimmed.indexOf("function jsCallArgs(");
  const helperEnd = helperStart < 0
    ? -1
    : trimmed.indexOf("function explicitPlayerPayloadUrls(", helperStart);
  if (helperStart >= 0 && helperEnd >= 0) {
    trimmed = trimmed.slice(0, helperStart) + trimmed.slice(helperEnd);
  }

  const scriptedStart = trimmed.indexOf("if(c.scriptedRequestMining&&!out.length){");
  const legacyStart = scriptedStart < 0
    ? -1
    : trimmed.indexOf(
      "if(c.documentRequestMining&&!out.length){var mined=documentForms(body,page);",
      scriptedStart,
    );
  if (scriptedStart >= 0 && legacyStart >= 0) {
    trimmed = trimmed.slice(0, scriptedStart) + trimmed.slice(legacyStart);
  }
  return trimmed;
}
