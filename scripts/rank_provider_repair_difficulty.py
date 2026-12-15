#!/usr/bin/env python3
"""Regenerate source-pinned difficulty notes; a score is never a proof gate."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from brain_counter_contract import typed_nonnegative_count

BASE = {"FULL OK": 1, "CANDIDATE OK": 3, "PROOF REFRESH REQUIRED": 3,
        "REGRESSION PROVIDER JS": 5, "CHAIN REACHED": 5, "ROUTE PROVEN": 5,
        "REGRESSION PROVIDER": 6, "NO PROOF": 6, "HARNESS MISMATCH": 7,
        "PROVIDER NETWORK BLOCKED": 8, "DISABLED": 9}
FLOOR = {"FULL OK": 1, "CANDIDATE OK": 3, "PROOF REFRESH REQUIRED": 3,
         "REGRESSION PROVIDER JS": 5, "CHAIN REACHED": 4, "ROUTE PROVEN": 5,
         "REGRESSION PROVIDER": 5, "NO PROOF": 6, "HARNESS MISMATCH": 8,
         "PROVIDER NETWORK BLOCKED": 8, "DISABLED": 8}
SOLUTIONS = {
    "monitor-only": "Refresh saved proof on exact bytes and official native client; historical FULL OK is not a new repair",
    "strict-playback-replay": "Pin parent and candidate, rematerialize and test two different works, all lanes, episode identity, HLS/audio/language/quality, and actual Android TV decoding",
    "player-continuation": "Use positive player response and sanitized HTTP shape as the causal anchor; generate a new Brain continuation Bloc only on evidence gain; reject repeated failed fingerprints",
    "backend-route-contract": "Compare backend, request roles, HTTP/TLS/WAF, cookies/headers and redirect timings; 2xx/route proof never implies terminal media",
    "lookup-to-player": "Trace search, detail, source and player by role-attributed deltas; mutate only when next stage is reached and replay exact bytes",
    "transport-differential": "Compare DNS/TLS/WAF/timeout, browser, residential transport and Android OkHttp; separate environment blocks without weakening checks",
    "disabled-rediscovery": "Keep disabled pending current-byte, identity-safe, decoded media evidence across all declared lanes",
}

def load(path: Path) -> dict[str, Any]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(obj, dict):
        raise ValueError(f"{path}: expected object")
    return obj

def grade(row: dict[str, Any], old_observations: int = 0, proof: dict[str, Any] | None = None) -> int:
    status = str(row.get("status") or "").upper()
    if status == "FULL OK":
        return 1
    issue = str(row.get("dominantIssue") or "").casefold()
    depths = [str(d).split("=", 1)[-1] for d in (row.get("evidenceDepth") or [])]
    score = BASE.get(status, 8)
    if "chain_reached" in depths:
        score -= 1
    elif depths and all(d == "none" for d in depths):
        score += 1
    if "provider_returned_streams" in issue:
        score -= 1
    if "waf" in issue or "network_exception" in issue:
        score += 2
    elif any(x in issue for x in ("timeout", "http_error", "zero_result")):
        score += 1
    if len(row.get("declaredLanes") or []) >= 3:
        score += 1
    if row.get("authorityClass") == "unproven-direct-candidate":
        score += 1
    # Memory 'repairObservations' is NOT a count of independent Repair attempts.
    if old_observations >= 500:
        score += 2
    elif old_observations >= 20:
        score += 1
    score = max(FLOOR.get(status, 6), min(score, 10))
    kind = str((proof or {}).get("kind") or "")
    if kind == "provisional_quick":
        score = min(score, 4)
    elif kind == "non_verified_fast_streams":
        score = min(score, 5)
    elif kind == "cross_client_divergence":
        score = max(4, min(score, 5))
    elif kind == "external_player_script_stall":
        score = max(score, 7)
    if status == "PROOF REFRESH REQUIRED" and len(row.get("declaredLanes") or []) >= 3:
        score = max(score, 4)
    return max(1, min(10, score))

def action(row: dict[str, Any], proof: dict[str, Any]) -> str:
    status = str(row.get("status") or "").upper()
    issue = str(row.get("dominantIssue") or "").casefold()
    depths = [str(d).split("=", 1)[-1] for d in row.get("evidenceDepth") or []]
    kind = str(proof.get("kind") or "")
    if status == "FULL OK":
        return "monitor-only"
    if status == "DISABLED":
        return "disabled-rediscovery"
    if status in {"HARNESS MISMATCH", "PROVIDER NETWORK BLOCKED"} or "waf" in issue or "network_exception" in issue:
        return "transport-differential"
    if status in {"CANDIDATE OK", "PROOF REFRESH REQUIRED", "REGRESSION PROVIDER JS"} or kind in {"provisional_quick", "cross_client_divergence"} or "provider_returned_streams" in issue:
        return "strict-playback-replay"
    if "chain_reached" in depths:
        return "player-continuation"
    if status == "ROUTE PROVEN":
        return "backend-route-contract"
    return "lookup-to-player"

def rank(census: dict[str, Any], plan: dict[str, Any], handoff: dict[str, Any], evidence: dict[str, Any]) -> dict[str, Any]:
    run = str(census.get("runId") or "")
    sha = str(census.get("triggerSha") or "").casefold()
    # Retest and the canonical Repair pipeline persist narrowly tagged,
    # source-pinned run IDs (e.g. 46768449284-retest or
    # 47898351940-post-repair-candidate). Both share the exact census/plan
    # run + source SHA attestation; arbitrary aliases still fail closed.
    if not re.fullmatch(r"[0-9]+(?:-retest|-post-repair-candidate)?", run) or not re.fullmatch(r"[a-f0-9]{40}", sha):
        raise ValueError("census run/sha missing or invalid")
    if str(plan.get("sourceRunId") or "") != run or str(plan.get("sourceTriggerSha") or "").casefold() != sha:
        raise ValueError("batch/census provenance mismatch")
    # A Census run identifier only pins the census and its batch plan. Repair
    # handoff observations and proof evidence can be updated afterwards without
    # changing that identifier. Bind the advisory snapshot to ALL four inputs,
    # otherwise a valid fresh ranking looks like corrupted stale notes.
    rank_input_digest = hashlib.sha256(
        json.dumps(
            {"census": census, "plan": plan, "handoff": handoff, "evidence": evidence},
            ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()
    memory = handoff.get("providers") if isinstance(handoff.get("providers"), dict) else {}
    proofs = evidence.get("observations") if isinstance(evidence.get("observations"), dict) else {}
    groups: dict[str, list[str]] = {}
    for group in plan.get("groups") or []:
        if isinstance(group, dict):
            for provider in group.get("providers") or []:
                groups.setdefault(str(provider).strip().casefold(), []).append(str(group.get("groupId") or ""))
    repair = set(census.get("repairQueue") or [])
    brain = set(census.get("brainQueue") or [])
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for source in census.get("providers") or []:
        if not isinstance(source, dict):
            continue
        provider = str(source.get("provider") or "").strip().casefold()
        if not provider or provider in seen:
            raise ValueError("invalid or duplicate census identity")
        seen.add(provider)
        historical = memory.get(provider) if isinstance(memory.get(provider), dict) else {}
        proof = proofs.get(provider) if isinstance(proofs.get(provider), dict) else {}
        old_count = typed_nonnegative_count(historical.get("repairObservations"), 9999)
        score = grade(source, old_count, proof)
        method = action(source, proof)
        rows.append({
            "provider": provider, "difficulty": score,
            "band": "facile" if score <= 3 else "moyen" if score <= 6 else "difficile" if score <= 8 else "complexe/bloqué",
            "status": source.get("status") or "",
            "dominantIssue": source.get("dominantIssue") or "",
            "declaredLanes": source.get("declaredLanes") or [],
            "evidenceDepth": source.get("evidenceDepth") or [],
            "testedThisRun": source.get("testedThisRun") is True,
            "confidence": "élevée" if source.get("testedThisRun") is True and proof else "moyenne" if source.get("testedThisRun") is True else "faible",
            "historicalRepairObservations": old_count,
            "repairQueue": provider in repair, "brainQueue": provider in brain,
            "causalGroups": groups.get(provider, []),
            "nextAction": method, "solution": SOLUTIONS[method],
            "additionalEvidence": proof, "certifiedNewRepair": False,
        })
    rows.sort(key=lambda r: (r["difficulty"], r["provider"]))
    # A stale Quick URL/count must not outrank a present-tense positive source.
    # This scheduling list NEVER grants identity, native playback or publication.
    # Exhausted NO PROOF and disabled cases remain Brain/authority work, not
    # candidates for a costly strict native decoder replay.
    def current_media_signal(row: dict[str, Any]) -> bool:
        return (
            row["testedThisRun"] is True
            and "provider_returned_streams" in str(row["dominantIssue"]).casefold()
        )

    qualification = [
        row for row in rows
        if row["status"] in {"PROOF REFRESH REQUIRED", "CANDIDATE OK"}
        or (
            row["status"] in {"CHAIN REACHED", "ROUTE PROVEN"}
            and (
                current_media_signal(row)
                or row["additionalEvidence"].get("kind") == "provisional_quick"
            )
        )
        or (row["status"] == "REGRESSION PROVIDER JS" and current_media_signal(row))
    ]
    def quick_priority(row: dict[str, Any]) -> tuple[int, int, str]:
        status = row["status"]
        proof = row["additionalEvidence"].get("kind")
        tier = (
            0 if status == "PROOF REFRESH REQUIRED"
            else 1 if status == "CANDIDATE OK"
            else 2 if current_media_signal(row)
            else 3 if proof == "provisional_quick"
            else 4
        )
        return tier, row["difficulty"], row["provider"]
    qualification.sort(key=quick_priority)
    bands: dict[str, int] = {}
    for row in rows:
        bands[row["band"]] = bands.get(row["band"], 0) + 1
    return {
        "schemaVersion": 1, "policy": "difficulty-estimate-only; never validation or mutation authority",
        "sourceCensusRunId": run, "sourceCensusSha": sha,
        "sourceBatchPlanRunId": plan.get("sourceRunId"),
        "sourceRankInputsSha256": rank_input_digest, "providerCount": len(rows),
        "testedThisRunCount": sum(row["testedThisRun"] for row in rows),
        "historicalFullOkCount": sum(row["status"] == "FULL OK" for row in rows),
        "certifiedNewRepairCount": 0, "bandCounts": bands,
        "quickQualificationCohort": [row["provider"] for row in qualification[:10]],
        "repairQueueByDifficulty": [row["provider"] for row in rows if row["repairQueue"]],
        "publicationAllowed": False, "productionMutationAuthority": False, "providers": rows,
    }

def render(data: dict[str, Any]) -> str:
    lines = [
        "# NiakVIO — difficulté estimée par provider", "",
        f"Source census: `{data['sourceCensusRunId']}` / `{data['sourceCensusSha']}`.",
        f"{data['providerCount']} recensés; {data['testedThisRunCount']} testés à ce census; {data['historicalFullOkCount']} FULL OK conservés; **0 nouvelle réparation fonctionnelle certifiée**.", "",
        "Note 1/10 = facile; 10/10 = complexe/bloqué. Diagnostic interne uniquement, aucune autorisation de mutation/publication.",
        "Les compteurs Repair sont des observations historiques, pas le nombre de tentatives indépendantes.", "",
        "## Qualification prioritaire (dix cas)", "",
        "| Provider | Note | État | Action |", "|---|---:|---|---|",
    ]
    by_id = {row["provider"]: row for row in data["providers"]}
    for provider in data["quickQualificationCohort"]:
        row = by_id[provider]
        lines.append(f"| {provider} | {row['difficulty']}/10 | {row['status']} | {row['nextAction']} |")
    lines += ["", "## Catalogue complet", "", "| Provider | Note | Confiance | Statut | Panne principale | Action |", "|---|---:|---|---|---|---|"]
    for row in data["providers"]:
        issue = str(row["dominantIssue"]).replace("|", "/")
        lines.append(f"| {row['provider']} | {row['difficulty']}/10 | {row['confidence']} | {row['status']} | {issue} | {row['nextAction']} |")
    lines += ["", "## Mécanismes et critères de validation", ""]
    for key, value in SOLUTIONS.items():
        lines.append(f"**{key}** : {value}.")
        lines.append("")
    lines.append("Aucun score ne prouve la lecture. Exiger mutation Brain, compilation, application, bytes rematérialisés, identité, épisodes, qualité, audio, sous-titres, lecteur natif et non-régression.")
    return "\n".join(lines) + "\n"

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path, default=ROOT / "automation/provider-repair-difficulty-latest.json")
    ap.add_argument("--markdown", type=Path, default=ROOT / "docs/PROVIDER_REPAIR_DIFFICULTY.md")
    args = ap.parse_args()
    output = rank(
        load(ROOT / "automation/provider-census-status.json"),
        load(ROOT / "automation/provider-repair-batch-plan-latest.json"),
        load(ROOT / "automation/provider-repair-learn-handoff-v1.json"),
        load(ROOT / "automation/provider-difficulty-evidence-v1.json"),
    )
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown.write_text(render(output), encoding="utf-8")
    print(f"FIELD_PROVIDER_DIFFICULTY run={output['sourceCensusRunId']} rows={output['providerCount']} tested={output['testedThisRunCount']} certified=0")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
