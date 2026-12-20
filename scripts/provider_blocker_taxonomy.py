#!/usr/bin/env python3
"""Separate provider blockers by technical handling layer.

These labels are diagnostic routing metadata. They never prove playback,
never change catalogue identity and never authorize publication. The census
keeps them apart because Cloudflare clearance, client JS/WASM emulation and
site-specific anti-bot protocols need different Brain handlers.
"""
from __future__ import annotations

from typing import Any

BLOCKER_CLASSES: dict[str, dict[str, str]] = {
    "cloudflare-challenge": {
        "label": "Cloudflare challenge",
        "emoji": "☁️",
        "meaning": "Cloudflare/Turnstile or a JS interstitial blocks the probe; a cleared browser session can open the source route",
        "handler": "cloudflare-bypass",
        "strategy": "cloudflare_browser_bypass_v1",
        "action": "use the existing Cloudflare browser-bypass skill to clear the challenge, then re-probe provider source discovery instead of stopping on the challenge",
    },
    "client-js-wasm": {
        "label": "Client JS/WASM encryption",
        "emoji": "🧩",
        "meaning": "playback/API requires protected client JavaScript or WASM; a plain HTTP fetch cannot derive the request contract",
        "handler": "client-runtime-adapter",
        "strategy": "client_js_wasm_runtime_adapter_v1",
        "action": "extract the client runtime contract and build a provider-owned request recipe; Cloudflare clearance alone does not unlock playback",
    },
    "site-antibot-protocol": {
        "label": "Site anti-bot protocol",
        "emoji": "🧱",
        "meaning": "site-specific bootstrap, proof-of-work or protected media-key protocol blocks terminal media",
        "handler": "protocol-session-adapter",
        "strategy": "site_antibot_protocol_adapter_v1",
        "action": "reproduce the bounded site anti-bot bootstrap/proof in the provider runtime before extracting media",
    },
    "upstream-network": {
        "label": "Upstream/network unavailable",
        "emoji": "🟤",
        "meaning": "the provider host itself is unreachable (DNS/connection/HTTP failure); no client challenge is established",
        "handler": "domain-refresh",
        "strategy": "qualified_authority_transport_differential_v2",
        "action": "refresh provider address/authority and re-probe the upstream before provider-code changes",
    },
    "none": {
        "label": "No classified blocker",
        "emoji": "—",
        "meaning": "no blocker class is proven for this provider row",
        "handler": "",
        "strategy": "",
        "action": "",
    },
}
ACTIONABLE_BLOCKER_CLASSES = (
    "cloudflare-challenge",
    "client-js-wasm",
    "site-antibot-protocol",
)
ALL_BLOCKER_CLASSES = tuple(BLOCKER_CLASSES)
BLOCKER_ROW_FIELDS = (
    "blockerClass", "blockerLabel", "blockerHandler",
    "blockerStrategy", "blockerAction", "blockerEvidence", "blockerSource",
)
BLOCKER_HANDLERS = {
    BLOCKER_CLASSES[key]["handler"]: key
    for key in ACTIONABLE_BLOCKER_CLASSES
}
_ALIASES = {
    "cloudflare": "cloudflare-challenge",
    "cloudflare-browser-challenge": "cloudflare-challenge",
    "client-wasm": "client-js-wasm",
    "client-wasm-encrypted": "client-js-wasm",
    "site-antibot": "site-antibot-protocol",
    "antibot-protocol": "site-antibot-protocol",
    "network": "upstream-network",
    "dead-domain": "upstream-network",
}


def canon(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def normalize_blocker_class(value: object) -> str:
    key = canon(value)
    key = _ALIASES.get(key, key)
    return key if key in BLOCKER_CLASSES else ""


def is_actionable_blocker(row: object) -> bool:
    if not isinstance(row, dict):
        return False
    return normalize_blocker_class(row.get("blockerClass")) in ACTIONABLE_BLOCKER_CLASSES


def _evidence_list(value: object) -> list[str]:
    if isinstance(value, list):
        values = value
    elif isinstance(value, str):
        values = [value]
    else:
        values = []
    out: list[str] = []
    for item in values:
        text = str(item or "").strip()
        if text and text not in out:
            out.append(text[:600])
    return out[:8]


def evidence_providers(payload: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    if not isinstance(payload, dict):
        return {}
    rows = payload.get("providers")
    if isinstance(rows, dict):
        return {
            canon(provider): row
            for provider, row in rows.items()
            if canon(provider) and isinstance(row, dict)
        }
    if isinstance(rows, list):
        return {
            canon(row.get("provider")): row
            for row in rows
            if isinstance(row, dict) and canon(row.get("provider"))
        }
    return {}


def blocker_fields(
    blocker_class: object,
    *,
    evidence: object = None,
    source: object = "",
) -> dict[str, Any]:
    key = normalize_blocker_class(blocker_class) or "none"
    meta = BLOCKER_CLASSES[key]
    return {
        "blockerClass": key,
        "blockerLabel": meta["label"],
        "blockerHandler": meta["handler"],
        "blockerStrategy": meta["strategy"],
        "blockerAction": meta["action"],
        "blockerEvidence": _evidence_list(evidence),
        "blockerSource": str(source or "").strip()[:160],
    }


def _waf_blocker_fields(
    provider: str,
    waf_evidence: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if not isinstance(waf_evidence, dict):
        return None
    rows = waf_evidence.get("rows")
    if not isinstance(rows, list):
        return None
    matching = [
        row for row in rows
        if isinstance(row, dict) and canon(row.get("provider")) == canon(provider)
    ]
    if not matching:
        return None
    cloudflare = [
        row for row in matching
        if "cloudflare" in canon(row.get("challenge"))
    ]
    if not cloudflare:
        return None
    evidence = []
    for row in cloudflare[:4]:
        lane = str(row.get("lane") or "unknown")
        challenge = str(row.get("challenge") or "cloudflare")
        status = row.get("fetchStatus")
        outcome = str(row.get("outcome") or "unknown")
        evidence.append(f"{lane}: challenge={challenge}, HTTP {status}, outcome={outcome}")
    return blocker_fields(
        "cloudflare-challenge",
        evidence=evidence,
        source="provider-waf-browser-session",
    )


def classify_provider(
    provider: object,
    row: object = None,
    waf_evidence: dict[str, Any] | None = None,
    blocker_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return blocker routing fields for one provider.

    Explicit measured evidence wins, then an already-projected census field,
    then Cloudflare-labelled browser-session evidence. Unknown stays ``none``
    rather than inventing a blocker class.
    """
    key = canon(provider)
    entry = evidence_providers(blocker_evidence).get(key)
    if entry:
        cls = normalize_blocker_class(entry.get("blockerClass") or entry.get("class"))
        if cls and cls != "none":
            return blocker_fields(
                cls,
                evidence=entry.get("evidence"),
                source=entry.get("source") or "provider-blocker-evidence",
            )
    if isinstance(row, dict):
        cls = normalize_blocker_class(row.get("blockerClass"))
        if cls and cls != "none":
            return blocker_fields(
                cls,
                evidence=row.get("blockerEvidence"),
                source=row.get("blockerSource") or "census-row",
            )
    from_waf = _waf_blocker_fields(key, waf_evidence)
    if from_waf:
        return from_waf
    if isinstance(row, dict) and str(row.get("status") or "").strip().upper() == "PROVIDER NETWORK BLOCKED":
        return blocker_fields(
            "upstream-network",
            evidence=[str(row.get("dominantIssue") or "provider network unavailable")],
            source="census-status",
        )
    return blocker_fields("none")


def apply_to_row(
    row: dict[str, Any],
    *,
    waf_evidence: dict[str, Any] | None = None,
    blocker_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    fields = classify_provider(
        row.get("provider"),
        row,
        waf_evidence=waf_evidence,
        blocker_evidence=blocker_evidence,
    )
    if fields.get("blockerClass") == "none" and not any(
        field in row for field in BLOCKER_ROW_FIELDS
    ):
        return row
    row.update(fields)
    return row


def blocker_queues(rows: list[dict[str, Any]]) -> dict[str, list[str]]:
    queues: dict[str, list[str]] = {key: [] for key in ACTIONABLE_BLOCKER_CLASSES}
    for row in rows:
        if not isinstance(row, dict):
            continue
        provider = str(row.get("provider") or "").strip().casefold()
        cls = normalize_blocker_class(row.get("blockerClass"))
        if not provider or cls not in queues:
            continue
        if str(row.get("status") or "").strip().upper() == "DISABLED":
            continue
        if row.get("brainCheckRequired") is not True:
            continue
        queues[cls].append(provider)
    for key in queues:
        queues[key] = sorted(set(queues[key]))
    return queues


def blocker_provider_ids(state: dict[str, Any] | None) -> list[str]:
    """Return non-disabled providers with an actionable blocker queue."""
    if not isinstance(state, dict):
        return []
    rows = {str(row.get("provider") or "").strip().casefold(): row
            for row in state.get("providers") or [] if isinstance(row, dict)}
    out: set[str] = set()
    queues = state.get("blockerQueues")
    if isinstance(queues, dict):
        for cls in ACTIONABLE_BLOCKER_CLASSES:
            values = queues.get(cls)
            if isinstance(values, list):
                out.update(canon(value) for value in values if canon(value))
    for provider, row in rows.items():
        if provider and is_actionable_blocker(row) and row.get("brainCheckRequired") is True:
            out.add(provider)
    disabled = {canon(value) for value in state.get("lifecycleDisabledQueue") or [] if canon(value)}
    disabled.update(provider for provider, row in rows.items()
                    if str(row.get("status") or "").strip().upper() == "DISABLED")
    return sorted(out - disabled)


def blocker_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {key: 0 for key in ALL_BLOCKER_CLASSES}
    for row in rows:
        if not isinstance(row, dict):
            continue
        if str(row.get("status") or "").strip().upper() == "DISABLED":
            continue
        key = normalize_blocker_class(row.get("blockerClass")) or "none"
        counts[key] = counts.get(key, 0) + 1
    return counts
