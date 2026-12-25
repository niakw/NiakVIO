#!/usr/bin/env python3
"""Build one read-only dashboard for disabled providers and recovery evidence.

The view combines current disabled catalogue providers with the disabled-byte
recovery queue and the latest recorded live observations. It never changes a
provider, manifest, workflow or publication state.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def load(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {} if default is None else default


def canon(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def sha256_file(path: Path) -> str:
    try:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()
    except OSError:
        return ""


def latest_observations(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for row in payload.get("observations") or []:
        if not isinstance(row, dict):
            continue
        provider = canon(row.get("provider"))
        if provider:
            latest[provider] = row
    return latest


def observation_blocker_and_next(observation: dict[str, Any] | None) -> tuple[dict[str, Any], dict[str, Any]]:
    if not isinstance(observation, dict):
        return (
            {
                "code": "not_observed_in_current_cycle",
                "detail": "No live disabled-byte recovery observation is recorded for this provider.",
            },
            {
                "action": "schedule_bounded_disabled_bytes_observation",
                "automated": True,
                "requiresBrainLlm": False,
                "reason": "Observe transport before any Learning or repair.",
            },
        )
    disposition = str(observation.get("disposition") or "").strip().casefold()
    run_id = str(observation.get("runId") or "")
    if disposition == "cross_fixture_payload_conflict":
        return (
            {
                "code": "cross_fixture_duplicate_duration",
                "detail": f"Run {run_id}: one playable payload duration is reused across distinct fixtures; no identity-verified lanes.",
            },
            {
                "action": "repair_candidate_with_distinct_identity_bound_streams",
                "automated": False,
                "requiresBrainLlm": False,
                "reason": "Learning stays closed until a real repaired candidate yields distinct streams with verified identity.",
            },
        )
    if disposition == "candidate_baseline_replay":
        return (
            {
                "code": "repair_remained_on_disabled_baseline",
                "detail": f"Run {run_id}: repaired candidate did not leave the disabled baseline; Learning and reactivation stay closed.",
            },
            {
                "action": "diagnose_baseline_replay_before_any_learning_repair",
                "automated": False,
                "requiresBrainLlm": False,
                "reason": "Reject replay of disabled bytes as candidate; require a fresh repaired candidate.",
            },
        )
    if disposition == "transport_inconclusive_replay":
        return (
            {
                "code": "transport_inconclusive",
                "detail": f"Run {run_id}: transport status is inconclusive; adversarial Brain and repair are skipped.",
            },
            {
                "action": "replay_observation_with_residential_transport",
                "automated": True,
                "requiresBrainLlm": False,
                "reason": "Repeat only the deterministic observation until transport is conclusive.",
            },
        )
    if disposition == "observation_only_historical_asset":
        return (
            {
                "code": "historical_observation_only",
                "detail": f"Run {run_id}: historical asset observed without reconstruction, Brain or repair; baseline bytes remain disabled.",
            },
            {
                "action": "prepare_historical_retire_or_keep_decision",
                "automated": False,
                "requiresBrainLlm": False,
                "reason": "Decide retire or keep from observation-only health; no mass Brain campaign is scheduled.",
            },
        )
    if observation.get("candidateHealthObserved") is True:
        candidate_status = canon(observation.get("candidateHealthStatus"))
        candidate_streams = observation.get("candidateStreamsPlayable")
        if candidate_status and candidate_status != "healthy" or candidate_streams == 0:
            streams_label = (
                str(candidate_streams) if isinstance(candidate_streams, (int, float)) else "inconnu"
            )
            return (
                {
                    "code": "reconstructed_candidate_not_playable",
                    "detail": f"Run {run_id}: reconstructed candidate health={candidate_status or 'inconnue'} with {streams_label} playable streams; disabled baseline health stays separate.",
                },
                {
                    "action": "repair_candidate_stream_extraction_before_new_bounded_repair",
                    "automated": False,
                    "requiresBrainLlm": False,
                    "reason": "Candidate bytes produced no playable stream; diagnose extraction before another Brain or Learning run.",
                },
            )
    return (
        {
            "code": f"recorded_disposition_{disposition or 'unknown'}",
            "detail": f"Run {run_id}: no automatic mutation is allowed from this disposition.",
        },
        {
            "action": "review_recorded_disposition_manually",
            "automated": False,
            "requiresBrainLlm": False,
            "reason": "Unknown disposition stays fail-closed.",
        },
    )


def build_dashboard(root: Path = ROOT) -> dict[str, Any]:
    catalog = load(root / "provider_catalog.json", {})
    provenance = load(root / "PROVENANCE.json", {})
    lifecycle = load(root / "automation/provider-disabled-lifecycle.json", {})
    queue = load(root / "automation/provider-disabled-recovery-queue.json", {})
    ledger = load(root / "automation/provider-disabled-reactivation-ledger.json", {})
    observations_payload = load(root / "automation/disabled-recovery-observations.json", {})
    observations = latest_observations(observations_payload)

    lifecycle_disabled = lifecycle.get("disabled") if isinstance(lifecycle.get("disabled"), dict) else {}
    provenance_rows = provenance.get("providers") if isinstance(provenance.get("providers"), dict) else {}
    ledger_rows = ledger.get("providers") if isinstance(ledger.get("providers"), dict) else {}
    queue_rows = {
        canon(row.get("provider")): row
        for row in queue.get("providers") or []
        if isinstance(row, dict) and canon(row.get("provider"))
    }

    current_disabled: list[dict[str, Any]] = []
    for item in catalog.get("providers") or []:
        if not isinstance(item, dict):
            continue
        scraper = item.get("scraper") if isinstance(item.get("scraper"), dict) else item
        provider = canon(item.get("canonicalId") or scraper.get("id"))
        filename = str(scraper.get("filename") or "")
        if not provider or not (scraper.get("enabled") is False or filename.startswith("provider-disabled/")):
            continue
        provenance_row = provenance_rows.get(provider) or provenance_rows.get(provider.upper()) or {}
        lifecycle_row = lifecycle_disabled.get(provider) or {}
        queue_row = queue_rows.get(provider) or {}
        ledger_row = ledger_rows.get(provider) or {}
        observation = observations.get(provider)
        file_sha = sha256_file(root / filename) if filename else ""
        provenance_sha = str(provenance_row.get("sha256") or "").casefold()

        reason = str(lifecycle_row.get("reason") or "")
        check_status = str(provenance_row.get("check_status") or "")
        activation_mode = str(provenance_row.get("activation_mode") or "")
        if (
            check_status == "pending_learning"
            or activation_mode == "onboarding_pending_learning"
            or provider == "hdfull"
        ):
            blocker = {
                "code": "operator_secrets_required",
                "detail": "Provider stays behind /login without operator credentials or media reading proof.",
            }
            next_run = {
                "action": "operator_supplies_github_secrets_then_onboarding_quick_lab",
                "automated": False,
                "requiresOperatorAction": True,
                "reason": "No automatic login, account creation or activation is allowed.",
            }
        elif reason == "auto_off_upstream_shutdown":
            blocker = {
                "code": "upstream_shutdown",
                "detail": f"Lifecycle disabled the provider: {reason}.",
            }
            next_run = {
                "action": "disabled_lifecycle_review_at_purge_after",
                "automated": True,
                "dueDate": lifecycle_row.get("purgeAfter"),
                "reason": "Keep disabled through the retention window; review only on evidence of upstream recovery.",
            }
        elif observation:
            blocker, next_run = observation_blocker_and_next(observation)
        else:
            blocker = {
                "code": "no_verified_media_proof",
                "detail": "No reading proof is recorded for the current disabled bytes.",
            }
            next_run = {
                "action": "schedule_bounded_disabled_bytes_observation",
                "automated": True,
                "requiresBrainLlm": False,
                "reason": "Observe transport before any Learning or repair.",
            }

        proof_status = "none"
        verified_lanes: list[str] = []
        proof_run_id = ""
        if ledger_row:
            proof_status = "reactivation_ledger_present"
            verified_lanes = sorted(str(x) for x in ledger_row.get("verifiedLanes") or [])
            proof_run_id = str(ledger_row.get("proofRunId") or "")

        current_disabled.append({
            "provider": provider,
            "name": str(scraper.get("name") or provider),
            "status": "disabled",
            "inCurrentCatalog": True,
            "catalog": {
                "filename": filename,
                "fileSha256": file_sha,
                "enabled": False,
                "supportedTypes": list(scraper.get("supportedTypes") or []),
                "contentLanguage": list(scraper.get("contentLanguage") or []),
            },
            "provenance": {
                "checkStatus": check_status,
                "activationMode": activation_mode,
                "activationEligible": provenance_row.get("activation_eligible"),
                "sha256": provenance_sha,
                "publishedFilename": provenance_row.get("published_filename"),
                "shaMatchesCurrentFile": bool(file_sha and provenance_sha and file_sha == provenance_sha),
            },
            "lifecycle": {
                "state": lifecycle_row.get("state"),
                "reason": reason,
                "disabledAt": lifecycle_row.get("disabledAt"),
                "purgeAfter": lifecycle_row.get("purgeAfter"),
                "manifestVisible": lifecycle_row.get("manifestVisible"),
            },
            "recoveryQueue": {
                "present": bool(queue_row),
                "brainLabEligible": queue_row.get("brainLabEligible"),
                "assetSha256": queue_row.get("assetSha256"),
                "lastCensusStatus": queue_row.get("lastCensusStatus"),
                "lastDominantIssue": queue_row.get("lastDominantIssue"),
            },
            "healthStatus": observation.get("healthStatus") if observation else None,
            "learningLaunched": bool(observation.get("learningLaunched")) if observation else False,
            "evidence": {
                "proofStatus": proof_status,
                "proofRunId": proof_run_id,
                "verifiedLanes": verified_lanes,
                "lastObservation": observation,
                "candidateHealthObserved": bool(observation.get("candidateHealthObserved")) if observation else False,
                "candidateHealthStatus": observation.get("candidateHealthStatus") if observation else None,
                "candidateStreamsPlayable": observation.get("candidateStreamsPlayable") if observation else None,
                "candidateSha256": observation.get("candidateSha256") if observation else None,
                "candidateProofVerified": bool(observation.get("candidateProofVerified")) if observation else False,
            },
            "candidateHealthObserved": bool(observation.get("candidateHealthObserved")) if observation else False,
            "candidateHealthStatus": observation.get("candidateHealthStatus") if observation else None,
            "candidateStreamsPlayable": observation.get("candidateStreamsPlayable") if observation else None,
            "candidateSha256": observation.get("candidateSha256") if observation else None,
            "candidateProofVerified": bool(observation.get("candidateProofVerified")) if observation else False,
            "blocker": blocker,
            "nextRun": next_run,
            "productionExecutionAllowed": False,
            "publicationAllowed": False,
            "autoAdvanceAllowed": False,
        })

    queue_view: list[dict[str, Any]] = []
    for provider, row in sorted(queue_rows.items()):
        observation = observations.get(provider)
        blocker, next_run = observation_blocker_and_next(observation)
        if blocker["code"] == "not_observed_in_current_cycle" and row.get("lastDominantIssue"):
            blocker = {
                "code": "last_census_issue_requires_observation",
                "detail": f"Last census issue: {row.get('lastDominantIssue')}.",
            }
        if row.get("brainLabEligible") is not True:
            blocker = {
                "code": "brain_lab_not_eligible",
                "detail": "Provider is not eligible for the bounded recovery lab.",
            }
            next_run = {
                "action": "keep_disabled_pending_review",
                "automated": False,
                "requiresBrainLlm": False,
                "reason": "No recovery run is scheduled for an ineligible provider.",
            }
        queue_view.append({
            "provider": provider,
            "status": "queued_disabled_bytes_observation",
            "inCurrentCatalog": any(item["provider"] == provider for item in current_disabled),
            "family": row.get("family"),
            "disabledReason": row.get("disabledReason"),
            "disabledAt": row.get("disabledAt"),
            "purgeAfter": row.get("purgeAfter"),
            "asset": row.get("asset"),
            "assetSha256": row.get("assetSha256"),
            "lastCensus": {
                "status": row.get("lastCensusStatus"),
                "dominantIssue": row.get("lastDominantIssue"),
                "laneVerdicts": list(row.get("lastLaneVerdicts") or []),
            },
            "brainLabEligible": row.get("brainLabEligible"),
            "healthStatus": (
                observation.get("healthStatus")
                if observation
                else row.get("lastCensusStatus")
            ),
            "learningLaunched": bool(observation.get("learningLaunched")) if observation else False,
            "evidence": {
                "lastObservation": observation,
                "latestDisposition": observation.get("disposition") if observation else None,
                "candidateHealthObserved": bool(observation.get("candidateHealthObserved")) if observation else False,
                "candidateHealthStatus": observation.get("candidateHealthStatus") if observation else None,
                "candidateStreamsPlayable": observation.get("candidateStreamsPlayable") if observation else None,
                "candidateSha256": observation.get("candidateSha256") if observation else None,
                "candidateProofVerified": bool(observation.get("candidateProofVerified")) if observation else False,
            },
            "candidateHealthObserved": bool(observation.get("candidateHealthObserved")) if observation else False,
            "candidateHealthStatus": observation.get("candidateHealthStatus") if observation else None,
            "candidateStreamsPlayable": observation.get("candidateStreamsPlayable") if observation else None,
            "candidateSha256": observation.get("candidateSha256") if observation else None,
            "candidateProofVerified": bool(observation.get("candidateProofVerified")) if observation else False,
            "blocker": blocker,
            "nextRun": next_run,
            "productionExecutionAllowed": bool(row.get("productionExecutionAllowed")),
            "publicationAllowed": bool(row.get("publicationAllowed")),
            "autoAdvanceAllowed": False,
        })

    observed_providers = sorted(
        {item["provider"] for item in queue_view if item["evidence"]["lastObservation"]}
        | {
            item["provider"]
            for item in current_disabled
            if item["evidence"].get("lastObservation")
        }
    )
    return {
        "schemaVersion": 1,
        "authority": "disabled-providers-dashboard-view-v1",
        "readOnly": True,
        "proofAuthority": False,
        "executionAuthority": False,
        "mutationAuthority": False,
        "publicationAuthority": False,
        "sources": {
            "catalog": "provider_catalog.json",
            "provenance": "PROVENANCE.json",
            "lifecycle": "automation/provider-disabled-lifecycle.json",
            "recoveryQueue": "automation/provider-disabled-recovery-queue.json",
            "reactivationLedger": "automation/provider-disabled-reactivation-ledger.json",
            "observations": "automation/disabled-recovery-observations.json",
            "recoveryQueueCensusRunId": queue.get("sourceCensusRunId"),
            "recoveryQueueUpdatedAt": queue.get("sourceLifecycleUpdatedAt"),
            "lifecycleUpdatedAt": lifecycle.get("updatedAt"),
        },
        "summary": {
            "currentDisabledCount": len(current_disabled),
            "recoveryQueueCount": len(queue_view),
            "observedProviderCount": len(observed_providers),
            "observedProviders": observed_providers,
            "currentDisabledWithMediaProof": sum(
                1 for item in current_disabled if item["evidence"]["verifiedLanes"]
            ),
            "autoAdvanceAllowed": False,
        },
        "currentDisabled": current_disabled,
        "recoveryQueue": queue_view,
    }


def cell(value: object) -> str:
    return str(value if value not in (None, "") else "—").replace("|", "/").replace("\n", " ")


def candidate_health_label(observation: dict[str, Any] | None) -> str:
    if not isinstance(observation, dict):
        return "non observé"
    if observation.get("candidateHealthObserved") is not True:
        return "non observé (observation seule)" if observation.get("disposition") == "observation_only_historical_asset" else "non observé"
    status = str(observation.get("candidateHealthStatus") or "inconnue")
    streams = observation.get("candidateStreamsPlayable")
    streams_label = str(streams) if isinstance(streams, (int, float)) else "?"
    return f"{status} ({streams_label} flux)"


def render_markdown(payload: dict[str, Any]) -> str:
    summary = payload["summary"]
    lines = [
        "# Tableau de bord — providers désactivés",
        "",
        "Vue en lecture seule générée par `scripts/build_disabled_providers_dashboard.py`.",
        "Aucune autorité de preuve, d'exécution, de mutation ou de publication.",
        "",
        "## Résumé",
        "",
        f"- Providers désactivés actuels : {summary['currentDisabledCount']}.",
        f"- Entrées dans la file d'observation des octets désactivés : {summary['recoveryQueueCount']}.",
        f"- Providers avec une observation live enregistrée : {summary['observedProviderCount']}.",
        f"- Providers désactivés actuels avec preuve de lecture : {summary['currentDisabledWithMediaProof']}.",
        "",
        "## Providers désactivés actuels",
        "",
        "| Provider | État | Preuve | Santé de base | Santé candidat | Blocage | Learning | Prochain run |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for item in payload["currentDisabled"]:
        evidence = item["evidence"]
        proof = (
            f"aucune preuve de lecture ; SHA fichier={item['catalog']['fileSha256'][:12] or 'absent'} ; "
            f"statut={item['provenance']['checkStatus'] or 'inconnu'}"
        )
        if evidence["verifiedLanes"]:
            proof = f"lanes vérifiées : {', '.join(evidence['verifiedLanes'])}"
        lines.append(
            "| "
            + " | ".join(
                [
                    cell(item["provider"]),
                    cell(item["status"]),
                    cell(proof),
                    cell(item.get("healthStatus") or "inconnue"),
                    cell(candidate_health_label(item["evidence"].get("lastObservation"))),
                    cell(item["blocker"]["code"]),
                    cell("lancé" if item["learningLaunched"] else "non lancé"),
                    cell(item["nextRun"]["action"]),
                ]
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "## File d'observation des octets désactivés",
            "",
            "| Provider | Statut file | Santé de base | Santé candidat | Dernière observation | Blocage | Learning | Prochain run |",
            "|---|---|---|---|---|---|---|---|",
        ]
    )
    for item in payload["recoveryQueue"]:
        observation = item["evidence"]["lastObservation"]
        observed = (
            f"run {observation.get('runId')} : {observation.get('disposition')}"
            if observation
            else "aucune observation enregistrée"
        )
        lines.append(
            "| "
            + " | ".join(
                [
                    cell(item["provider"]),
                    cell("éligible" if item["brainLabEligible"] else "non éligible"),
                    cell(item.get("healthStatus") or "inconnue"),
                    cell(candidate_health_label(observation)),
                    cell(observed),
                    cell(item["blocker"]["code"]),
                    cell("lancé" if item["learningLaunched"] else "non lancé"),
                    cell(item["nextRun"]["action"]),
                ]
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "## Sources",
            "",
            f"- File de récupération : census `{payload['sources']['recoveryQueueCensusRunId']}`.",
            "- Observations live : `automation/disabled-recovery-observations.json`.",
            "- Aucune activation, réparation ou publication n'est déclenchée par cette vue.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument(
        "--json-output",
        type=Path,
        default=ROOT / "automation/disabled-providers-dashboard.json",
    )
    parser.add_argument(
        "--markdown-output",
        type=Path,
        default=ROOT / "docs/DISABLED_PROVIDERS_DASHBOARD.md",
    )
    args = parser.parse_args()
    payload = build_dashboard(args.root.resolve())
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    args.markdown_output.parent.mkdir(parents=True, exist_ok=True)
    args.markdown_output.write_text(render_markdown(payload), encoding="utf-8")
    summary = payload["summary"]
    print(
        "FIELD_DISABLED_PROVIDERS_DASHBOARD",
        f"current={summary['currentDisabledCount']}",
        f"queue={summary['recoveryQueueCount']}",
        f"observed={summary['observedProviderCount']}",
        "publication_authority=false",
        "mutation_authority=false",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
