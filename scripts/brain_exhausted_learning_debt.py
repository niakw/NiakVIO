#!/usr/bin/env python3
"""Source-attested Fast exhaustion is Learning debt, never media-proof authority.

A historical negative may defer an automatic Fast cohort only when it is a
real completed zero-gain attempt and current source has no fresh media proof.
Explicit operator retests remain valid; no provider/manifests are modified.
"""
from __future__ import annotations

import re
from typing import Any


def cid(value: Any) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def exhausted_learning_debt(status: dict[str, Any]) -> set[str]:
    """Only proven zero-gain Fast debt is auto-deferred; explicit retests remain possible.

    This is a scheduler hint, not a proof status or a repair eligibility change.
    A newer current-source media observation overrides the historical negative.
    """
    prior = status.get("lastRepairAttempt")
    if not isinstance(prior, dict):
        return set()
    if (prior.get("noProgressReason") != "experiment_variants_exhausted"
            or type(prior.get("acceptedRepairCount")) is not int
            or prior["acceptedRepairCount"] != 0
            or prior.get("candidateProviders") != []
            or prior.get("validatedProviders") != []
            or not re.fullmatch(r"[0-9]{6,18}", str(prior.get("runId") or ""))
            or not re.fullmatch(r"[0-9]{6,18}", str(prior.get("sourceCensusRunId") or ""))):
        return set()
    selected, deferred = prior.get("selectedProviders"), prior.get("deferredToLearningSlotProviders")
    if (not isinstance(selected, list) or not isinstance(deferred, list)
            or not selected or not deferred
            or any(not isinstance(p, str) or not cid(p) for p in selected + deferred)):
        return set()
    selected_ids, deferred_ids = {cid(p) for p in selected}, {cid(p) for p in deferred}
    if not deferred_ids <= selected_ids:
        return set()
    media = status.get("mediaEvidence") if isinstance(status.get("mediaEvidence"), dict) else {}
    fresh = {cid(p) for p in media.get("mediaPositiveFreshProviders") or [] if isinstance(p, str)}
    for row in status.get("providers") or []:
        if isinstance(row, dict) and row.get("testedThisRun") is True and row.get("mediaLatestPositiveLanes"):
            fresh.add(cid(row.get("provider")))
    return deferred_ids - fresh


