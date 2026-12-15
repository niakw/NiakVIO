#!/usr/bin/env python3
"""Select one executable Learning handoff from source-pinned official Android TV evidence.

Read-only. A Brain TV route is NOT a model invocation nor permission to mutate.
The native feedback workflow dispatches Learning separately after this gate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

SHA40 = re.compile(r"[a-f0-9]{40}\Z")
SHA256 = re.compile(r"[a-f0-9]{64}\Z")
IDENT = re.compile(r"[a-z0-9][a-z0-9-]{0,95}\Z")
RUN_ID = re.compile(r"[0-9]{8,20}\Z")
DENIED = ("proofAuthority", "publicationAuthority", "nativePlaybackAuthority",
          "providerMutationAuthority")


def safe_flags(value: dict, flags=DENIED) -> bool:
    return all(value.get(flag) is False for flag in flags)


def safe_id(value: object) -> bool:
    return isinstance(value, str) and bool(IDENT.fullmatch(value))


def published_digest(root: Path, scope: str, provider: str) -> str:
    if scope not in ("manifest.json", "vf/manifest.json"):
        return ""
    manifest = json.loads((root / scope).read_text(encoding="utf-8"))
    rows = [item for item in (manifest.get("scrapers") or [])
            if isinstance(item, dict) and item.get("id") == provider
            and item.get("enabled") is True]
    if len(rows) != 1:
        return ""
    raw = rows[0].get("filename")
    if not isinstance(raw, str):
        return ""
    # Published manifest paths may be ../providers from the VF directory.
    path = (root / scope).parent / raw
    resolved = path.resolve()
    providers = (root / "providers").resolve()
    if resolved.parent != providers or not resolved.name.endswith(".js") or not resolved.is_file():
        return ""
    return hashlib.sha256(resolved.read_bytes()).hexdigest()


def select(root: Path, route: dict, ledger: dict, census: dict, dispatch_ledger: dict) -> dict:
    status = {"schemaVersion": 1, "eligible": False, "reason": "no_safe_llm_repair",
              "modelExecuted": False, "publicationAuthority": False}
    source = route.get("sourceNiakvioSha")
    run = str(route.get("nativeRunId") or "")
    if (route.get("schemaVersion") != 1 or route.get("authority") != "android-tv-brain-route-plan-only"
            or route.get("primaryClient") != "tv" or not safe_flags(route)
            or route.get("modelExecuted") is not False
            or not isinstance(source, str) or not SHA40.fullmatch(source)
            or not RUN_ID.fullmatch(run)
            or ledger.get("schemaVersion") != 1
            or ledger.get("authority") != "official-android-tv-emulator-diagnostic-only"
            or ledger.get("primaryClient") != "tv" or not safe_flags(ledger)):
        raise ValueError("untrusted native Brain route or history")
    if (dispatch_ledger.get("schemaVersion") != 2
            or not isinstance(dispatch_ledger.get("providers"), dict)):
        raise ValueError("invalid Learning dispatch ledger")
    repair = set(census.get("repairQueue") or [])
    disabled = set(census.get("lifecycleDisabledQueue") or [])
    if not isinstance(census.get("providers"), list) or not repair:
        raise ValueError("missing current census repair eligibility")
    candidates = []
    for decision in route.get("routes") or []:
        if not isinstance(decision, dict):
            continue
        provider, fixture = decision.get("provider"), decision.get("fixture")
        if not safe_id(provider) or not safe_id(fixture):
            continue
        if (decision.get("mode") != "llm_repair"
                or decision.get("targetLayer") != "provider"
                or decision.get("nextStep") != "source_pinned_brain_causal_diagnosis"
                or decision.get("modelExecuted") is not False or not safe_flags(decision)
                or decision.get("candidateExperiment") or decision.get("followupCoreExperiment")
                or decision.get("followupCoreDedupeExperiment")
                or provider not in repair or provider in disabled):
            continue
        matches = [row for row in (ledger.get("rows") or []) if isinstance(row, dict)
                   and row.get("provider") == provider and row.get("fixture") == fixture
                   and row.get("sourceNiakvioSha") == source
                   and str(row.get("nativeRunId") or "") == run
                   and row.get("manifestScope") in ("manifest.json", "vf/manifest.json")
                   and row.get("appSelected") is True
                   and row.get("readerEvidenceComplete") is True
                   and row.get("nativeExtractionZeroObserved") is True
                   and row.get("nativeExtractionPositiveObserved") is not True
                   and safe_flags(row)]
        if len(matches) != 1:
            continue
        evidence = matches[0]
        digest = evidence.get("providerArtifactSha256")
        if not isinstance(digest, str) or not SHA256.fullmatch(digest):
            continue
        if published_digest(root, evidence["manifestScope"], provider) != digest:
            # Historical proof was valid for its original bytes, not today's JS.
            continue
        signature = decision.get("diagnosticSignature")
        strategy = decision.get("strategy")
        if (not isinstance(signature, str) or len(signature) > 120
                or not isinstance(strategy, str) or len(strategy) > 95):
            continue
        # Stable over repeat runs on identical bytes, unlike a run-id hash.
        causal = {"provider": provider, "fixture": fixture, "sha256": digest,
                  "diagnosticSignature": signature, "strategy": strategy,
                  "targetLayer": "provider", "mode": "llm_repair"}
        fingerprint = hashlib.sha256(json.dumps(causal, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")).hexdigest()
        prior = dispatch_ledger["providers"].get(provider)
        prior = prior if isinstance(prior, dict) else {}
        already = prior.get("dispatchedFingerprints") or []
        if fingerprint in already or fingerprint == prior.get("lastDispatchedFingerprint"):
            status["reason"] = "previously_dispatched_fingerprint"
            continue
        candidates.append({"provider": provider, "fixture": fixture,
                           "sourceNiakvioSha": source, "nativeRunId": run,
                           "providerArtifactSha256": digest,
                           "dispatchFingerprint": fingerprint,
                           "diagnosticSignature": signature})
    if not candidates:
        return status
    candidates.sort(key=lambda row: (row["provider"], row["fixture"]))
    return {**status, **candidates[0], "eligible": True, "reason": "exact_current_provider_llm_repair",
            "otherEligibleDeferred": len(candidates) - 1}


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path("."))
    p.add_argument("--route", type=Path, required=True)
    p.add_argument("--history", type=Path, required=True)
    p.add_argument("--census", type=Path, required=True)
    p.add_argument("--dispatch-ledger", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    load = lambda path: json.loads(path.read_text(encoding="utf-8"))
    result = select(a.root.resolve(), load(a.route), load(a.history),
                    load(a.census), load(a.dispatch_ledger))
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("FIELD_BRAIN_NATIVE_TV_LEARNING_GATE status=" + result["reason"]
          + " eligible=" + str(result["eligible"]).lower()
          + " model_executed=false provider=" + result.get("provider", "none"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
