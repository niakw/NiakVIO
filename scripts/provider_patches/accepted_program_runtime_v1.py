#!/usr/bin/env python3
"""Reusable Provider v3 Lego for Brain-accepted adaptive runtime programs.

The accepted program already holds strict identity/playback proof.  This Lego
embeds the audited V5 adaptive runtime generated from those accepted options so
the published provider executes the same bounded recovery path that was proven
in the Brain sandbox.  It never grants playback authority by itself: every
returned stream still goes through the V5 media/identity proof gates.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.GENERIC.ACCEPTED_PROGRAM.RUNTIME.V1"
GENERIC_REUSABLE = True
POST_CORE = True
MARKER = "NIAKVIO_ACCEPTED_PROGRAM_RUNTIME_V1"

V5_PATH = Path(__file__).resolve().parent / "adaptive_runtime_recovery_v5.py"
_spec = importlib.util.spec_from_file_location("nuvio_adaptive_runtime_recovery_v5_accepted", V5_PATH)
if _spec is None or _spec.loader is None:
    raise RuntimeError(f"cannot load {V5_PATH}")
_v5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_v5)

URL_OLD = (
    'var target=new URL(u);Object.keys(params).forEach(function(k)'
    '{target.searchParams.set(k,s(params[k]))});u=target.toString()'
)
URL_NEW = (
    'var target=String(u),hash="",hi=target.indexOf("#");'
    'if(hi>=0){hash=target.slice(hi);target=target.slice(0,hi)}'
    'var qi=target.indexOf("?"),root=qi>=0?target.slice(0,qi):target,'
    'baseQ=qi>=0?target.slice(qi+1):"",pairs=[];if(baseQ)pairs.push(baseQ);'
    'Object.keys(params).forEach(function(k){pairs.push(encodeURIComponent(k)+"="+encodeURIComponent(s(params[k])))});'
    'u=root+(pairs.length?"?"+pairs.join("&"):"")+hash'
)


def apply(
    text: str,
    options: dict[str, Any] | None = None,
    context: dict[str, Any] | None = None,
    **_kwargs: Any,
) -> str:
    raw = dict(options or {})
    provider_id = str(
        raw.get("provider")
        or raw.get("providerId")
        or (context or {}).get("provider_id")
        or ""
    ).strip().casefold().replace("_", "-")
    if not provider_id:
        raise ValueError("accepted program Lego requires provider")
    context_provider = str((context or {}).get("provider_id") or "").strip().casefold().replace("_", "-")
    if context_provider and context_provider != provider_id:
        raise ValueError(
            f"accepted program Lego provider mismatch: {provider_id} != {context_provider}"
        )
    base_url = str(raw.get("base_url") or raw.get("baseUrl") or "").strip().rstrip("/")
    if not base_url.startswith(("http://", "https://")):
        raise ValueError("accepted program Lego requires HTTP(S) base_url")
    cfg = dict(raw)
    cfg["provider_name"] = str(raw.get("provider_name") or raw.get("providerName") or provider_id)
    cfg["base_url"] = base_url
    origins = raw.get("endpoint_origins") if isinstance(raw.get("endpoint_origins"), list) else []
    if not origins:
        cfg["endpoint_origins"] = [base_url]
    wrapper = _v5.apply("", options=cfg).strip()
    if wrapper.count(URL_OLD) != 1:
        raise ValueError("accepted program Lego lost URL parameter builder")
    wrapper = wrapper.replace(URL_OLD, URL_NEW, 1)
    # The accepted program runtime already owns the proven recovery path. Do not
    # spend the provider fetch budget on the pre-repair native getStreams first.
    native_start = 'var nativeTimedOut=false;try{native=await Promise.race(['
    native_end = '])}catch(_){}finally{'
    if wrapper.count(native_start) != 1 or wrapper.count(native_end) < 1:
        raise ValueError("accepted program Lego lost native call anchor")
    start = wrapper.index(native_start)
    finish = wrapper.index(native_end, start)
    wrapper = wrapper[:start] + 'var nativeTimedOut=false;try{native=[]}catch(_){}finally{' + wrapper[finish + len(native_end):]
    if "searchParams.set(" in wrapper or "searchParams.delete(" in wrapper:
        raise ValueError("accepted program Lego retains QuickJS-incompatible URLSearchParams mutation")
    if "NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5:" not in wrapper:
        raise ValueError("accepted program Lego lost V5 marker")
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtimeFamily": "brain-accepted-adaptive-runtime-v1",
            "source": "strict-brain-accepted-runtime-program",
            "terminalProofRequired": True,
            "genericReusable": True,
            "legacyExecutableSeed": False,
            "upstreamJsExecuted": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
