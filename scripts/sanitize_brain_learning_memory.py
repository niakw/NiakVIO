#!/usr/bin/env python3
"""Sanitize persistent Brain Learning memory for read-only Repair priors.

Validated learned skill metadata and a bounded, sanitized executed-negative
experiment ledger cross from brain-learning/proposals into Repair. The ledger is
prior-only: it may prevent re-running an already rejected hypothesis, but it
never grants mutation, proof, acceptance, or publication authority. Proposals,
provider patches, endpoints, native diagnostics and raw execution content are
deliberately discarded.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

SCRIPTS=Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:sys.path.insert(0,str(SCRIPTS))
from brain_llm_experiment import validated_public_or_empty
from brain_network_memory import sanitize_network_execution_delta, sanitize_network_execution_summary

URLISH = re.compile(r"(?i)(?:https?://|\b(?:authorization|cookie|token|secret)\s*[:=])")


def load(path: Path) -> dict[str, Any]:
    value=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value,dict):
        raise ValueError("Learning memory must be an object")
    return value


def clean_text(value: object, limit: int) -> str:
    text=" ".join(str(value or "").split())[:limit]
    if URLISH.search(text):
        raise ValueError("unsafe URL/credential-shaped text in learned skill memory")
    return text


def clean_list(value: object, limit: int, item_limit: int) -> list[str]:
    if not isinstance(value,list):
        return []
    out=[]
    for raw in value[:limit]:
        text=clean_text(raw,item_limit)
        if text and text not in out:
            out.append(text)
    return out


def safe_int(value: object, limit: int = 1000000) -> int:
    try:
        return max(0,min(limit,int(value or 0)))
    except (TypeError,ValueError,OverflowError):
        return 0


def strict_evidence_count(value: object, limit: int = 1000000) -> int:
    """Never fabricate executed work from coercible bool/float/string input.

    Learning negative-memory counters are proof inputs, not UI convenience
    numbers. Keep the prior JSON integer type intact across sanitization.
    """
    return min(limit, max(0, value)) if type(value) is int else 0


def sanitize_experiment(raw: object) -> dict[str, Any] | None:
    """Retain only explicit executed/generation-negative evidence, never payloads."""
    if not isinstance(raw,dict):
        return None
    outcome=str(raw.get("lastOutcome") or "").strip().casefold().replace("-","_")
    execution=raw.get("executionObserved") is True and outcome not in {"not_generated","profile_unavailable"}
    generation=raw.get("generationAttemptObserved") is True or outcome=="not_generated"
    if not execution and not generation:
        return None
    if outcome in {"accepted","verified","success"}:
        return None
    try:
        provider=clean_text(raw.get("providerId"),160).casefold().replace("_","-")
        signature=clean_text(raw.get("signature"),160)
        profile=clean_text(raw.get("profile"),96).casefold()
        failure=clean_text(raw.get("failureClass"),96).casefold().replace("-","_")
        if not provider or not signature or not profile:
            return None
        parent_sha=clean_text(raw.get("parentArtifactSha256"),64).casefold()
        parent_authority=clean_text(raw.get("parentAuthority"),80).casefold()
        positive_fp=clean_text(raw.get("positiveProgramFingerprint"),256).casefold()
        strategy_fp=clean_text(raw.get("strategyImplementationFingerprint"),256).casefold()
        llm_fp=clean_text(raw.get("llmAdvisorExperimentFingerprint"),64).casefold()
        llm_experiment=validated_public_or_empty(raw.get("llmAdvisorExperiment"),llm_fp)
        llm_kind=clean_text(raw.get("llmAdvisorGuidanceKind"),64).casefold()
        capability=clean_text(raw.get("capabilityStrategy"),96).casefold()
        stage=clean_text(raw.get("observedPipelineStage"),64).casefold()
        version=clean_text(raw.get("providerVersion") or "*",64)
    except ValueError:
        return None

    try:
        last_reason=clean_text(raw.get("lastReason"),240)
    except ValueError:
        last_reason="unsafe-detail-redacted"

    evidence_raw=raw.get("lastExecutionEvidence") if isinstance(raw.get("lastExecutionEvidence"),dict) else {}
    try:
        exploration_reason=clean_text(evidence_raw.get("explorationReason"),120)
    except ValueError:
        exploration_reason="unsafe-detail-redacted"
    evidence={
        "streamsReturnedBefore":strict_evidence_count(evidence_raw.get("streamsReturnedBefore"),10000),
        "streamsReturnedAfter":strict_evidence_count(evidence_raw.get("streamsReturnedAfter"),10000),
        "streamsPlayableBefore":strict_evidence_count(evidence_raw.get("streamsPlayableBefore"),10000),
        "streamsPlayableAfter":strict_evidence_count(evidence_raw.get("streamsPlayableAfter"),10000),
        "identityContradictionsBefore":strict_evidence_count(evidence_raw.get("identityContradictionsBefore"),10000),
        "identityContradictionsAfter":strict_evidence_count(evidence_raw.get("identityContradictionsAfter"),10000),
        "explorationReason":exploration_reason,
    }
    network_summary=sanitize_network_execution_summary(raw.get("networkExecutionSummary"))
    network_delta=sanitize_network_execution_delta(raw.get("networkExecutionDelta"))
    return {
        "providerId":provider,
        "providerVersion":version,
        "parentArtifactSha256":parent_sha,
        "parentAuthority":parent_authority,
        "failureClass":failure,
        "signature":signature,
        "profile":profile,
        "positiveProgramFingerprint":positive_fp,
        "strategyImplementationFingerprint":strategy_fp,
        "llmAdvisorExperimentFingerprint":llm_fp,
        "llmAdvisorExperiment":llm_experiment,
        "llmAdvisorGuidanceKind":llm_kind,
        "llmAdvisorMetaGapGeneration":safe_int(raw.get("llmAdvisorMetaGapGeneration"),1000),
        "experimentVariant":safe_int(raw.get("experimentVariant"),1000),
        "experimentGeneration":max(1,safe_int(raw.get("experimentGeneration"),1000)),
        "capabilityStrategy":capability,
        "observedPipelineStage":stage,
        "attempts":strict_evidence_count(raw.get("attempts")),
        "failures":strict_evidence_count(raw.get("failures")),
        "consecutiveFailures":strict_evidence_count(raw.get("consecutiveFailures")),
        "successes":strict_evidence_count(raw.get("successes")),
        "progresses":strict_evidence_count(raw.get("progresses")),
        "lastOutcome":outcome,
        "lastReason":last_reason,
        "executionObserved":execution,
        "causalExerciseObserved":raw.get("causalExerciseObserved") is True,
        "generationAttemptObserved":generation,
        "lastExecutionEvidence":evidence,
        "networkExecutionSummary":network_summary,
        "networkExecutionDelta":network_delta,
        "lastObservedRunId":safe_int(raw.get("lastObservedRunId"),999999999999),
        "lastObservedAt":(
            str(raw.get("lastObservedAt") or "")[:40]
            if re.fullmatch(r"[0-9T:+.Z-]{10,40}",str(raw.get("lastObservedAt") or ""))
            else ""
        ),
        "memoryRole":"sanitized-learning-negative-prior",
    }


def sanitize_skill(raw: object) -> dict[str, Any] | None:
    if not isinstance(raw,dict) or raw.get("validated") is not True:
        return None
    skill_id=clean_text(raw.get("id"),160)
    failure=clean_text(raw.get("failureClass") or raw.get("failure_class"),96)
    profile=clean_text(raw.get("profile"),96)
    if not skill_id or not failure or not profile:
        return None
    maturity=str(raw.get("maturity") or "experimental")
    if maturity not in {"experimental","candidate","trusted"}:
        maturity="experimental"
    confidence=raw.get("confidence")
    # A validated skill is an actual transferable strategy prior. Do not
    # coerce True to 1.0 confidence or malformed success counts to success.
    if type(confidence) not in (int,float) or not math.isfinite(confidence):
        return None
    if not 0 <= confidence <= 1:
        return None
    for field in ("successCount","failureCount"):
        count=raw.get(field,0)
        if type(count) is not int or count < 0 or count > 1000000:
            return None
    return {
        "id":skill_id,
        "failureClass":failure,
        "profile":profile,
        "actions":clean_list(raw.get("actions"),12,240),
        "capabilities":clean_list(raw.get("capabilities"),24,64),
        "providers":[x.casefold().replace("_","-") for x in clean_list(raw.get("providers"),96,128)],
        "signatures":clean_list(raw.get("signatures"),96,160),
        "capabilityStrategies":[x.casefold() for x in clean_list(raw.get("capabilityStrategies"),24,96)],
        "observedPipelineStages":[x.casefold() for x in clean_list(raw.get("observedPipelineStages"),24,64)],
        "successCount":strict_evidence_count(raw.get("successCount",0)),
        "failureCount":strict_evidence_count(raw.get("failureCount",0)),
        "validated":True,
        "confidence":confidence,
        "maturity":maturity,
        # Learning memory may suggest hypotheses, never auto-apply them in Repair.
        "autoApply":False,
        "lastValidatedMode":clean_text(raw.get("lastValidatedMode"),32),
        "memoryRole":"sanitized-learning-hypothesis-prior",
    }


def sanitize(value: dict[str, Any]) -> dict[str, Any]:
    if value.get("publicationAllowed") is not False or value.get("productionWritesAllowed") is not False:
        raise ValueError("Learning memory is not explicitly read-only")
    raw_skills=value.get("learnedSkills")
    skills={}
    if isinstance(raw_skills,dict):
        for key,raw in list(raw_skills.items())[:400]:
            skill=sanitize_skill(raw)
            if not skill:
                continue
            safe_key=clean_text(key or skill["id"],192)
            if safe_key:
                skills[safe_key]=skill
    raw_memory=value.get("experimentMemory") if isinstance(value.get("experimentMemory"),dict) else {}
    experiments=[]
    for raw in (raw_memory.get("entries") or [])[:16000]:
        item=sanitize_experiment(raw)
        if item is not None:
            experiments.append(item)
    return {
        "schemaVersion":1,
        "sourceSchemaVersion":max(0,int(value.get("schemaVersion") or 0)),
        "generatedAt":clean_text(value.get("generatedAt"),64),
        "publicationAllowed":False,
        "productionWritesAllowed":False,
        "learnedSkills":skills,
        "learnedSkillCount":len(skills),
        "experimentMemory":{"schemaVersion":1,"entries":experiments},
        "negativeExperimentCount":len(experiments),
        "discardedFields":[
            "proposals","learningQueue","nativeReaderRepairMemory",
            "historicalTraining","nativeFeedback","rawExecutionContent",
        ],
        "policy":"hypothesis-and-negative-prior-only; ordinary Repair policy and current-byte gates remain authoritative",
    }


def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    payload=sanitize(load(args.input))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"FIELD_BRAIN_LEARNING_MEMORY_IMPORT skills={payload['learnedSkillCount']} negative_experiments={payload['negativeExperimentCount']} source_schema={payload['sourceSchemaVersion']}")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
