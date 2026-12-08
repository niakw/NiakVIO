#!/usr/bin/env python3
"""Convert Brain-LLM output into bounded, executable, non-authoritative guidance."""
from __future__ import annotations
import argparse,json,math,re,sys
from pathlib import Path
from typing import Any
SCRIPT_DIR=Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:sys.path.insert(0,str(SCRIPT_DIR))
from brain_llm_experiment import from_proposal,fingerprint
STRATEGY_TO_PROFILE={
 "provider-owned-origin-header-and-domain-replay":"provider_origin_failover_v1",
 "search-detail-player-terminal-traversal":"proven_route_terminal_traversal_v1",
 "terminal-media-extractor-with-playback-validation":"chain_terminal_extractor_v1",
 "same-provider-candidate-program-replay":"retained_candidate_replay_v1",
 "proven-request-program-and-terminal-extraction":"player_media_extractor_v1",
 "enumerate-stream-variants-before-global-cap":"player_media_extractor_v1",
 "discover-api-from-current-page-and-bundles":"search_contract_inference_v1",
 "bind-catalogue-result-to-requested-identity":"identity_alias_search_traversal_v1",
}
ALLOWED_PROFILES=frozenset(STRATEGY_TO_PROFILE.values());PROVIDER_ID=re.compile(r"^[a-z0-9][a-z0-9._-]{0,159}$")
def canon(v):return str(v or "").strip().casefold().replace("_","-")
def safe_sha(v):
 raw=str(v or "").strip().casefold();return raw if re.fullmatch(r"[0-9a-f]{40}",raw) else ""
def load_jsonl(path):
 out=[]
 if not path.is_file():return out
 for line in path.read_text(encoding="utf-8").splitlines():
  if not line.strip():continue
  try:v=json.loads(line)
  except json.JSONDecodeError:continue
  if isinstance(v,dict):out.append(v)
 return out
def _finite_confidence(value:Any)->float:
 if isinstance(value,bool):return 0.
 try:score=float(value)
 except (TypeError,ValueError,OverflowError):return 0.
 if not math.isfinite(score):return 0.
 return max(0.,min(1.,score))
def sanitize(rows:list[dict[str,Any]],*,source_sha:str,brain_llm_sha:str,min_confidence:float)->dict[str,Any]:
 if isinstance(min_confidence,bool) or not math.isfinite(float(min_confidence)) or not 0<=min_confidence<=1:
  raise ValueError("minimum confidence must be finite and between zero and one")
 source_sha=safe_sha(source_sha);brain_llm_sha=safe_sha(brain_llm_sha)
 if not source_sha or not brain_llm_sha:raise ValueError("source and Brain-LLM SHAs must be exact 40-hex commits")
 guidance=[];seen=set()
 for row in rows:
  if not isinstance(row,dict) or row.get("ok") is not True:continue
  provider=canon(row.get("provider"));proposal=row.get("proposal")
  if not provider or not PROVIDER_ID.fullmatch(provider) or not isinstance(proposal,dict) or canon(proposal.get("provider_id"))!=provider:continue
  strategy=canon(proposal.get("strategy"));profile=STRATEGY_TO_PROFILE.get(strategy,"");target=canon(proposal.get("target_layer"));failure=canon(row.get("failure_class"))
  confidence=_finite_confidence(proposal.get("confidence"))
  # The pinned Brain advisor schema requires a native boolean abstain field.
  if proposal.get("abstain") is not False or target!="provider" or confidence<min_confidence or profile not in ALLOWED_PROFILES:continue
  # A single invalid Qwen proposal must not suppress healthy family guidance.
  if "experiment" in proposal and not isinstance(proposal["experiment"],dict):continue
  try:experiment=from_proposal(proposal.get("experiment"),strategy=strategy)
  except (TypeError,ValueError):continue
  fp=fingerprint(experiment);key=(provider,profile,fp)
  if key in seen:continue
  seen.add(key);guidance.append({"providerId":provider,"failureClass":failure,"targetLayer":"provider","strategy":strategy,"profile":profile,"confidence":round(confidence,6),"priorOnly":True,"experiment":experiment,"experimentFingerprint":fp})
 return {"schemaVersion":2,"sourceSha":source_sha,"brainLlmSha":brain_llm_sha,"publicationAuthority":False,"directMutationAuthority":False,"proofAuthority":False,"rawMutationContentRetained":False,"minConfidence":min_confidence,"providerCount":len({r["providerId"] for r in guidance}),"rows":guidance}
def rejection_reason(row:Any,min_confidence:float)->str:
 # Emit only a bounded reason code, never Qwen text or source content.
 if not isinstance(row,dict) or row.get("ok") is not True:
  return "upstream_model_error"
 provider=canon(row.get("provider"));proposal=row.get("proposal")
 if not provider or not PROVIDER_ID.fullmatch(provider) or not isinstance(proposal,dict) or canon(proposal.get("provider_id"))!=provider:
  return "provider_binding_rejected"
 # Mirror the admission boundary: do not mislabel an ungrounded causal
 # layer or explicit model abstention as an unknown provider executor. Real
 # 67movies Qwen route was layer=unknown before its proposal was discarded.
 if proposal.get("abstain") is not False:
  return "abstained_or_missing_boolean"
 if canon(proposal.get("target_layer"))!="provider":
  return "non_provider_layer"
 if _finite_confidence(proposal.get("confidence"))<min_confidence:
  return "low_confidence"
 strategy=canon(proposal.get("strategy"))
 if strategy not in STRATEGY_TO_PROFILE:
  return "unmapped_strategy"
 if "experiment" in proposal and not isinstance(proposal["experiment"],dict):
  return "invalid_experiment"
 try:from_proposal(proposal.get("experiment"),strategy=strategy)
 except (TypeError,ValueError):return "invalid_experiment"
 return "eligible_or_duplicate"

def main():
 p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--source-sha",required=True);p.add_argument("--brain-llm-sha",required=True);p.add_argument("--min-confidence",type=float,default=.8);a=p.parse_args()
 if not math.isfinite(a.min_confidence) or not 0<=a.min_confidence<=1:raise SystemExit("--min-confidence must be between 0 and 1")
 raw_rows=load_jsonl(a.input)
 report=sanitize(raw_rows,source_sha=a.source_sha,brain_llm_sha=a.brain_llm_sha,min_confidence=a.min_confidence)
 a.output.parent.mkdir(parents=True,exist_ok=True)
 a.output.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
 from collections import Counter
 reasons=Counter(rejection_reason(row,a.min_confidence) for row in raw_rows)
 safe_counts=",".join(f"{key}:{reasons[key]}" for key in sorted(reasons)) or "none"
 print(f"FIELD_BRAIN_LLM_GUIDANCE_FILTER input={len(raw_rows)} accepted={len(report['rows'])} reasons={safe_counts} private_content_retained=false")
 print(f"FIELD_BRAIN_LLM_GUIDANCE providers={report['providerCount']} rows={len(report['rows'])} experiments={len(report['rows'])} brain_llm_sha={report['brainLlmSha'][:12]}")
 return 0
if __name__=="__main__":raise SystemExit(main())
