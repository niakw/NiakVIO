#!/usr/bin/env python3
"""Build a read-only closure plan for the historical disabled-byte queue."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
AUTHORITY_KEYS = (
    "proofAuthority",
    "executionAuthority",
    "mutationAuthority",
    "publicationAuthority",
)


def canon(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def load(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {} if default is None else default


def latest_observations(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for row in payload.get("observations") or []:
        if isinstance(row, dict):
            provider = canon(row.get("provider"))
            if provider:
                latest[provider] = row
    return latest


def decide(row: dict[str, Any], observation: dict[str, Any] | None) -> dict[str, Any]:
    issue = str(row.get("lastDominantIssue") or "")
    if observation:
        health = str(observation.get("healthStatus") or "inconnue")
        disposition = str(observation.get("disposition") or "inconnue")
        candidate_observed = observation.get("candidateHealthObserved") is True
        candidate_status = str(observation.get("candidateHealthStatus") or "inconnue")
        candidate_streams = observation.get("candidateStreamsPlayable")
        if observation.get("candidateProofVerified") is True:
            return {
                "decision": "keep_for_operator_reactivation_review",
                "reason": "A repaired candidate proof is verified; operator review is still required before any reactivation.",
                "nextAction": "operator_review_verified_candidate_without_auto_reactivation",
                "automated": False,
            }
        if candidate_observed and candidate_status != "healthy":
            streams_label = str(candidate_streams) if isinstance(candidate_streams, (int, float)) else "inconnue"
            return {
                "decision": "keep_for_bounded_candidate_extraction_repair",
                "reason": (
                    f"Reconstructed candidate health is {candidate_status} with {streams_label} playable streams; "
                    "fix extraction in the candidate patch before a new bounded lab, without reactivation."
                ),
                "nextAction": "rerun_bounded_candidate_repair_after_extraction_fix",
                "automated": False,
            }
        if candidate_observed and canon(candidate_status) == "healthy":
            streams_label = str(candidate_streams) if isinstance(candidate_streams, (int, float)) else "inconnue"
            return {
                "decision": "keep_for_candidate_proof_review",
                "reason": (
                    f"Reconstructed candidate health is healthy with {streams_label} playable streams, "
                    "but the candidate proof is not verified; keep for bounded proof and identity review, without reactivation."
                ),
                "nextAction": "review_candidate_proof_and_identity_without_reactivation",
                "automated": False,
            }
        if disposition == "observation_only_historical_asset":
            if canon(health) == "healthy":
                return {
                    "decision": "keep_for_identity_only_review",
                    "reason": "Observation-only run reports healthy transport; identity-verified lanes still need review without Brain.",
                    "nextAction": "review_identity_evidence_without_brain_or_reactivation",
                    "automated": False,
                }
            return {
                "decision": "retire_historical_asset",
                "reason": (
                    f"Observation-only run reports {health} for an archived asset absent from catalogue and manifests; "
                    "retirement is proposed without deleting bytes."
                ),
                "nextAction": "operator_review_retire_proposal_no_deletion",
                "automated": False,
            }
        return {
            "decision": "retire_historical_asset",
            "reason": (
                f"Observed disposition {disposition} with health {health}; the archived asset is absent from catalogue "
                "and manifests and does not justify another Brain run. Retirement is a proposal only."
            ),
            "nextAction": "operator_review_retire_proposal_no_deletion",
            "automated": False,
        }
    if canon(row.get("provider")) == "anime-ultime" or issue.startswith("provider_network_zero_result"):
        return {
            "decision": "retire_historical_asset",
            "reason": (
                f"Last census is conclusive failure ({issue or 'inconnue'}) on an archived asset whose purge date "
                "has passed; propose retirement without another observation or Brain run."
            ),
            "nextAction": "operator_review_retire_proposal_no_deletion",
            "automated": False,
        }
    return {
        "decision": "observe_once_observation_only",
        "reason": (
            f"Last census issue is transport-like ({issue or 'inconnue'}); one historical observation-only run "
            "can decide retire or keep without reconstruction, Brain LLM or Learning."
        ),
        "nextAction": "dispatch_observation_only_historical_lab",
        "automated": True,
    }


def build(root: Path = ROOT) -> dict[str, Any]:
    queue = load(root / "automation/provider-disabled-recovery-queue.json", {})
    observations_payload = load(root / "automation/disabled-recovery-observations.json", {})
    observations = latest_observations(observations_payload)
    providers: list[dict[str, Any]] = []
    decision_counts: dict[str, int] = {}
    for row in sorted(queue.get("providers") or [], key=lambda item: canon(item.get("provider"))):
        if not isinstance(row, dict):
            continue
        provider = canon(row.get("provider"))
        if not provider:
            continue
        observation = observations.get(provider)
        decision = decide(row, observation)
        decision_counts[decision["decision"]] = decision_counts.get(decision["decision"], 0) + 1
        providers.append({
            "provider": provider,
            "observed": observation is not None,
            "latestRunId": observation.get("runId") if observation else None,
            "latestDisposition": observation.get("disposition") if observation else None,
            "healthStatus": observation.get("healthStatus") if observation else None,
            "candidateHealthObserved": bool(observation.get("candidateHealthObserved")) if observation else False,
            "candidateHealthStatus": observation.get("candidateHealthStatus") if observation else None,
            "candidateStreamsPlayable": observation.get("candidateStreamsPlayable") if observation else None,
            "candidateSha256": observation.get("candidateSha256") if observation else None,
            "candidateProofVerified": bool(observation.get("candidateProofVerified")) if observation else False,
            "lastCensusIssue": str(row.get("lastDominantIssue") or ""),
            "purgeAfter": row.get("purgeAfter"),
            "decision": decision["decision"],
            "reason": decision["reason"],
            "nextAction": decision["nextAction"],
            "automated": bool(decision["automated"]),
            "requiresBrainLlm": False,
            "deletionPerformed": False,
            "productionMutationAllowed": False,
            "reactivationAllowed": False,
        })
    observed = [item for item in providers if item["observed"]]
    return {
        "schemaVersion": 1,
        "authority": "disabled-recovery-historical-closure-plan-v1",
        "readOnly": True,
        "proofAuthority": False,
        "executionAuthority": False,
        "mutationAuthority": False,
        "publicationAuthority": False,
        "sources": {
            "recoveryQueue": "automation/provider-disabled-recovery-queue.json",
            "observations": "automation/disabled-recovery-observations.json",
        },
        "summary": {
            "queueCount": len(providers),
            "observedCount": len(observed),
            "unobservedCount": len(providers) - len(observed),
            "decisionCounts": dict(sorted(decision_counts.items())),
            "brainLlmRequiredCount": 0,
            "deletionPerformed": False,
            "autoReactivationAllowed": False,
        },
        "providers": providers,
    }


def cell(value: object) -> str:
    return str(value if value not in (None, "") else "—").replace("|", "/").replace("\n", " ")


def render_markdown(payload: dict[str, Any]) -> str:
    summary = payload["summary"]
    lines = [
        "# Plan de clôture — file historique des octets désactivés",
        "",
        "Vue en lecture seule générée par `scripts/plan_disabled_recovery_historical_closure.py`.",
        "Aucune suppression, réactivation, mutation ou publication n'est exécutée.",
        "Aucune entrée ne demande de campagne Brain de masse (`brainLlmRequiredCount=0`).",
        "",
        "## Résumé",
        "",
        f"- Entrées de la file historique : {summary['queueCount']}.",
        f"- Entrées avec observation enregistrée : {summary['observedCount']}.",
        f"- Entrées sans observation : {summary['unobservedCount']}.",
        "- Décisions proposées : "
        + ", ".join(f"`{key}` {value}" for key, value in summary["decisionCounts"].items())
        + ".",
        "- Aucune suppression effectuée ; toute décision de retrait reste une proposition opérateur.",
        "",
        "## Décision par provider",
        "",
        "| Provider | Décision | Observation | Santé de base | Santé candidat | Cause census | Prochaine action | Brain |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for item in payload["providers"]:
        observation = (
            f"run {item['latestRunId']} : {item['latestDisposition']}"
            if item["observed"]
            else "aucune"
        )
        candidate = (
            f"{item['candidateHealthStatus']} ({item['candidateStreamsPlayable']} flux)"
            if item["candidateHealthObserved"]
            else "non observé"
        )
        lines.append(
            "| "
            + " | ".join([
                cell(item["provider"]),
                cell(item["decision"]),
                cell(observation),
                cell(item["healthStatus"] or "inconnue"),
                cell(candidate),
                cell(item["lastCensusIssue"]),
                cell(item["nextAction"]),
                cell("requis" if item["requiresBrainLlm"] else "non requis"),
            ])
            + " |"
        )
    lines.extend([
        "",
        "## Sources",
        "",
        "- File : `automation/provider-disabled-recovery-queue.json`.",
        "- Observations : `automation/disabled-recovery-observations.json`.",
        "- Une observation seule (`observation_only=true`) mesure la santé sans reconstruction, Brain LLM, Learning ni autorité de publication.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument(
        "--json-output",
        type=Path,
        default=ROOT / "automation/disabled-recovery-historical-closure.json",
    )
    parser.add_argument(
        "--markdown-output",
        type=Path,
        default=ROOT / "docs/BRAIN_DISABLED_RECOVERY_HISTORICAL_CLOSURE_2026-12-25.md",
    )
    args = parser.parse_args()
    payload = build(args.root.resolve())
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    args.markdown_output.parent.mkdir(parents=True, exist_ok=True)
    args.markdown_output.write_text(render_markdown(payload), encoding="utf-8")
    summary = payload["summary"]
    print(
        "FIELD_DISABLED_RECOVERY_HISTORICAL_CLOSURE",
        f"queue={summary['queueCount']}",
        f"observed={summary['observedCount']}",
        f"unobserved={summary['unobservedCount']}",
        f"decisions={json.dumps(summary['decisionCounts'], separators=(',', ':'))}",
        "read_only=true",
        "brain_llm_required=0",
        "deletion=false",
        "publication_authority=false",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
