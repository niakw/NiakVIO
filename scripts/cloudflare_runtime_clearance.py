#!/usr/bin/env python3
"""Bridge the existing Cloudflare bypass skill to adaptive provider runtimes.

The browser helper clears a navigation challenge and returns the resulting
cookies plus the exact User-Agent that earned them. Node workers receive that
bounded clearance for the matching provider hosts only. This module never
proves identity or playback, and it never changes publication gates.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
BRAIN_ORACLES = SCRIPTS / "brain_oracles"
for _path in (str(SCRIPTS), str(BRAIN_ORACLES)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from provider_blocker_taxonomy import canon, normalize_blocker_class

STATUS_PATH = ROOT / "automation" / "provider-census-status.json"
EVIDENCE_PATH = ROOT / "automation" / "provider-blocker-evidence.json"
WAF_BROWSER_EVIDENCE_PATH = ROOT / "automation" / "provider-waf-browser-session-latest.json"
OVERRIDES_PATH = ROOT / "provider-overrides.json"
HUBS_PATH = ROOT / "provider-hubs.json"


def _load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _provider_rows(payload: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    rows = (payload or {}).get("providers")
    if isinstance(rows, dict):
        return {canon(key): value for key, value in rows.items() if canon(key) and isinstance(value, dict)}
    if isinstance(rows, list):
        return {
            canon(row.get("provider")): row
            for row in rows
            if isinstance(row, dict) and canon(row.get("provider"))
        }
    return {}


def _status_has_waf_challenge(row: dict[str, Any] | None) -> bool:
    if not isinstance(row, dict):
        return False
    for key in ("dominantIssue", "latestLaneVerdicts"):
        value = row.get(key)
        text = " ".join(str(item or "") for item in value) if isinstance(value, list) else str(value or "")
        if "provider-waf-challenge" in canon(text):
            return True
    return False


def provider_needs_cloudflare_bypass(
    provider_id: object,
    *,
    status: dict[str, Any] | None = None,
    evidence: dict[str, Any] | None = None,
) -> bool:
    provider = canon(provider_id)
    if not provider:
        return False
    status_row = _provider_rows(status if isinstance(status, dict) else _load_json(STATUS_PATH)).get(provider) or {}
    if normalize_blocker_class(status_row.get("blockerClass")) == "cloudflare-challenge":
        return True
    if _status_has_waf_challenge(status_row):
        return True
    evidence_row = _provider_rows(evidence if isinstance(evidence, dict) else _load_json(EVIDENCE_PATH)).get(provider) or {}
    return normalize_blocker_class(evidence_row.get("blockerClass") or evidence_row.get("class")) == "cloudflare-challenge"


def clearance_requires_cookies(
    provider_id: object,
    *,
    overrides: dict[str, Any] | None = None,
) -> bool:
    """Require a browser-issued cookie instead of accepting a UA-only pass."""
    provider = canon(provider_id)
    if not provider:
        return False
    overrides = overrides if isinstance(overrides, dict) else _load_json(OVERRIDES_PATH)
    patch = (overrides.get("provider_patches") or {}).get(provider)
    return isinstance(patch, dict) and patch.get("cloudflare_clearance_require_cookies") is True


def clearance_target_urls(
    provider_id: object,
    *,
    overrides: dict[str, Any] | None = None,
    hubs: dict[str, Any] | None = None,
) -> list[str]:
    """Return the official site plus bounded external player clearance origins.

    Some providers host the Cloudflare-protected player on a separate domain.
    The override key is an explicit list of HTTP(S) URLs, capped at four, so
    the browser clearance can issue bounded cookies for those exact hosts.
    """
    provider = canon(provider_id)
    if not provider:
        return []
    overrides = overrides if isinstance(overrides, dict) else _load_json(OVERRIDES_PATH)
    patch = (overrides.get("provider_patches") or {}).get(provider)
    patch = patch if isinstance(patch, dict) else {}
    urls: list[str] = []
    site = official_site_url(provider, overrides=overrides, hubs=hubs)
    if site:
        urls.append(site)
    raw = patch.get("cloudflare_clearance_urls")
    if isinstance(raw, list):
        for value in raw:
            url = str(value or "").strip()
            if not url.startswith(("http://", "https://")) or len(url) > 500:
                continue
            try:
                if not urlparse(url).hostname:
                    continue
            except ValueError:
                continue
            url = url.rstrip("/")
            if url not in urls:
                urls.append(url)
            if len(urls) >= 5:
                break
    return urls


def official_site_url(
    provider_id: object,
    *,
    overrides: dict[str, Any] | None = None,
    hubs: dict[str, Any] | None = None,
) -> str:
    provider = canon(provider_id)
    if not provider:
        return ""
    overrides = overrides if isinstance(overrides, dict) else _load_json(OVERRIDES_PATH)
    hubs = hubs if isinstance(hubs, dict) else _load_json(HUBS_PATH)
    patch = (overrides.get("provider_patches") or {}).get(provider)
    patch = patch if isinstance(patch, dict) else {}
    for key in ("official_site", "site", "base", "official_hub"):
        value = str(patch.get(key) or "").strip().rstrip("/")
        if value.startswith(("http://", "https://")):
            return value
    hub = _provider_rows(hubs).get(provider) or {}
    for key in ("direct", "officialSite", "site", "base"):
        value = str(hub.get(key) or "").strip().rstrip("/")
        if value.startswith(("http://", "https://")):
            return value
    return ""


def _clean_user_agent(value: object) -> str:
    user_agent = str(value or "").strip()
    if not user_agent or len(user_agent) > 512 or any(ch in user_agent for ch in "\r\n"):
        return ""
    return user_agent


def evidence_content_user_agent(
    provider_id: object,
    *,
    evidence_path: Path | str | None = None,
) -> str:
    """Return the explicit UA that already reached provider content.

    Priority is a Chromium profile that reached non-challenge content. If no
    browser profile reached content, accept a transport profile from the same
    proof (direct HTTP or OkHttp JVM) that reached content with an explicit UA.
    The default browser profile (no explicit UA) and challenge-only rows never
    authorize an override.
    """
    provider = canon(provider_id)
    if not provider:
        return ""
    path = Path(evidence_path) if evidence_path is not None else WAF_BROWSER_EVIDENCE_PATH
    payload = _load_json(path)
    rows = payload.get("rows") if isinstance(payload.get("rows"), list) else []
    for row in rows:
        if not isinstance(row, dict) or canon(row.get("provider")) != provider:
            continue
        profiles = row.get("clientProfileMatrix")
        if isinstance(profiles, list):
            for profile in profiles:
                if not isinstance(profile, dict):
                    continue
                if str(profile.get("outcome") or "") != "browser_content_reached":
                    continue
                user_agent = _clean_user_agent(profile.get("userAgent"))
                if user_agent:
                    return user_agent
        for key in ("directHttpProfile", "okHttpJvmProfile", "desktopOkHttpJvmProfile"):
            profile = row.get(key)
            if not isinstance(profile, dict):
                continue
            if not str(profile.get("outcome") or "").endswith("content_reached"):
                continue
            user_agent = _clean_user_agent(profile.get("userAgent"))
            if user_agent:
                return user_agent
    return ""


def _safe_cookie_rows(raw: object, site_urls: list[str] | None = None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    allowed_hosts: list[str] = []
    for url in site_urls or []:
        try:
            host = (urlparse(str(url)).hostname or "").lower()
        except ValueError:
            host = ""
        if host and host not in allowed_hosts:
            allowed_hosts.append(host)
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        value = str(item.get("value") or "").strip()
        domain = str(item.get("domain") or "").strip().lower()
        path = str(item.get("path") or "/").strip() or "/"
        if not name or not value or not domain:
            continue
        if len(name) > 128 or len(value) > 4096 or len(domain) > 253 or len(path) > 256:
            continue
        if not re.fullmatch(r"[A-Za-z0-9_.\-]+", name):
            continue
        if not re.fullmatch(r"[a-z0-9.\-]+", domain):
            continue
        if allowed_hosts:
            bare_domain = domain.lstrip(".")
            if not any(
                host == bare_domain or host.endswith("." + bare_domain)
                for host in allowed_hosts
            ):
                continue
        if not path.startswith("/") or any(ch in path for ch in "\r\n;"):
            path = "/"
        if any(ch in value for ch in "\r\n;,"):
            continue
        row: dict[str, Any] = {
            "name": name,
            "value": value,
            "domain": domain,
            "path": path,
            "secure": item.get("secure") is True,
            "httpOnly": item.get("httpOnly") is True,
        }
        if row not in out:
            out.append(row)
        if len(out) >= 40:
            break
    return out


def acquire_cloudflare_clearance(
    provider_id: object,
    *,
    fetcher_factory: Any | None = None,
    status: dict[str, Any] | None = None,
    evidence: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    hubs: dict[str, Any] | None = None,
    timeout: int = 10,
    wait_ms: int = 25000,
    max_browser_fetches: int = 1,
) -> dict[str, Any]:
    provider = canon(provider_id)
    if not provider_needs_cloudflare_bypass(provider, status=status, evidence=evidence):
        return {"status": "not-needed", "provider": provider}
    site = official_site_url(provider, overrides=overrides, hubs=hubs)
    targets = clearance_target_urls(provider, overrides=overrides, hubs=hubs)
    if not site or not targets:
        return {"status": "no-site", "provider": provider}
    require_cookies = clearance_requires_cookies(provider, overrides=overrides)
    fetcher = None
    challenge_check = None
    previous_user_agent = os.environ.get("NIAKVIO_CF_USER_AGENT")
    applied_user_agent = ""
    try:
        if fetcher_factory is not None:
            fetcher = fetcher_factory()
        else:
            from cloudflare_bypass import CloudflareBypassFetcher, is_cloudflare_challenge

            if not str(previous_user_agent or "").strip():
                evidence_user_agent = evidence_content_user_agent(provider)
                if evidence_user_agent:
                    os.environ["NIAKVIO_CF_USER_AGENT"] = evidence_user_agent
                    applied_user_agent = evidence_user_agent
            fetcher = CloudflareBypassFetcher(
                timeout=timeout,
                wait_ms=wait_ms,
                max_browser_fetches=max_browser_fetches,
                force_browser=require_cookies,
            )
            challenge_check = is_cloudflare_challenge
        fetch = getattr(fetcher, "fetch", fetcher)
        results: list[tuple[str, dict[str, Any]]] = []
        for target in targets:
            fetched = fetch(target)
            if isinstance(fetched, dict):
                results.append((target, fetched))
        if not results:
            return {"status": "bypass-failed", "provider": provider, "siteUrl": site, "reason": "invalid_fetch_result"}
        allowed_urls = [target for target, _ in results]
        for _, fetched in results:
            final = str(fetched.get("url") or "")
            if final and final not in allowed_urls:
                allowed_urls.append(final)
        cookies: list[dict[str, Any]] = []
        user_agent = ""
        cookie_user_agent = ""
        via = ""
        final_url = ""
        challenge_present = False
        failed_status = 0
        failure_reason = ""
        success_count = 0
        for target, result in results:
            still_challenge = bool(challenge_check is not None and challenge_check(result))
            if still_challenge:
                challenge_present = True
            if result.get("ok") is not True or still_challenge:
                if not failed_status:
                    failed_status = int(result.get("status") or 0)
                    failure_reason = str(
                        result.get("error") or ("challenge_still_present" if still_challenge else "challenge_not_cleared")
                    )[:160]
                continue
            success_count += 1
            added_cookie = False
            for row in _safe_cookie_rows(result.get("cookies"), allowed_urls):
                if row not in cookies:
                    cookies.append(row)
                    added_cookie = True
            target_agent = str(
                result.get("userAgent")
                or result.get("serviceUserAgent")
                or ""
            ).strip()
            if not user_agent and target_agent:
                user_agent = target_agent
            if added_cookie and target_agent and not cookie_user_agent:
                cookie_user_agent = target_agent
            if not via and result.get("via"):
                via = str(result.get("via"))[:80]
            if not final_url:
                final_url = str(result.get("url") or target)[:500]
        if not success_count:
            return {
                "status": "bypass-failed",
                "provider": provider,
                "siteUrl": site,
                "httpStatus": failed_status,
                "reason": failure_reason or ("challenge_still_present" if challenge_present else "challenge_not_cleared"),
            }
        user_agent = str(
            cookie_user_agent
            or user_agent
            or applied_user_agent
            or previous_user_agent
            or ""
        ).strip()
        if len(user_agent) > 512 or any(ch in user_agent for ch in "\r\n"):
            user_agent = ""
        if not cookies:
            if require_cookies:
                return {
                    "status": "no-cookies",
                    "provider": provider,
                    "siteUrl": site,
                    "reason": "required_cookie_missing",
                }
            # Some protected origins allow the proven TV User-Agent through
            # without issuing cookies. The current fetch already used that UA
            # and reached real content, so hand only the UA to provider workers.
            if applied_user_agent and user_agent:
                return {
                    "status": "cleared",
                    "provider": provider,
                    "siteUrl": site,
                    "finalUrl": final_url or site,
                    "userAgent": user_agent,
                    "cookies": [],
                    "via": "evidence-ua",
                    "evidenceUaOnly": True,
                    "obtainedAt": datetime.now(timezone.utc).isoformat(),
                }
            return {"status": "no-cookies", "provider": provider, "siteUrl": site}
        return {
            "status": "cleared",
            "provider": provider,
            "siteUrl": site,
            "finalUrl": final_url or site,
            "userAgent": user_agent,
            "cookies": cookies[:40],
            "via": via or "browser-bypass",
            "obtainedAt": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as error:  # noqa: BLE001 - bypass failure must not abort Brain
        return {
            "status": "bypass-failed",
            "provider": provider,
            "siteUrl": site,
            "reason": f"{type(error).__name__}:{str(error)[:120]}",
        }
    finally:
        if applied_user_agent:
            if previous_user_agent is None:
                os.environ.pop("NIAKVIO_CF_USER_AGENT", None)
            else:
                os.environ["NIAKVIO_CF_USER_AGENT"] = previous_user_agent
        close = getattr(fetcher, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass


def acquire_clearances(
    provider_ids: list[str] | set[str] | tuple[str, ...],
    *,
    max_providers: int = 3,
    **kwargs: Any,
) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    seen: set[str] = set()
    for raw in provider_ids or []:
        provider = canon(raw)
        if not provider or provider in seen:
            continue
        seen.add(provider)
        if len(out) >= max(1, int(max_providers)):
            break
        if not provider_needs_cloudflare_bypass(
            provider,
            status=kwargs.get("status"),
            evidence=kwargs.get("evidence"),
        ):
            continue
        clearance = acquire_cloudflare_clearance(provider, **kwargs)
        if clearance.get("status") == "cleared":
            out[provider] = clearance
    return out


def registry_provider_ids(registry: object) -> list[str]:
    if not isinstance(registry, dict):
        return []
    out: list[str] = []
    for row in registry.get("candidates") or []:
        if not isinstance(row, dict):
            continue
        provider = canon(row.get("canonical_id") or row.get("upstream_id") or row.get("provider"))
        if provider and provider not in out:
            out.append(provider)
    return out


def write_clearance_file(clearances: dict[str, dict[str, Any]]) -> Path:
    payload = {
        "schemaVersion": 1,
        "providers": {
            canon(provider): row
            for provider, row in clearances.items()
            if isinstance(row, dict) and row.get("status") == "cleared"
        },
    }
    fd, name = tempfile.mkstemp(prefix="nuvio-cf-clearance-", suffix=".json")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            os.unlink(name)
        except OSError:
            pass
        raise
    return Path(name)
