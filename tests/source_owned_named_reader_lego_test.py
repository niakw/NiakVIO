#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT/"scripts") not in sys.path:
    sys.path.insert(0,str(ROOT/"scripts"))
spec=importlib.util.spec_from_file_location("source_reader_lego",ROOT/"scripts/provider_patches/source_owned_named_reader_runtime_v1.py")
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

BASE="/* BEGIN NIAKVIO_PROVIDER */\n\"use strict\";\nmodule.exports={getStreams:async function(){return []}};\n/* END NIAKVIO_PROVIDER */\n"
options={
    "provider":"corsflix",
    "provider_name":"CorsFlix",
    "base_url":"https://corsflix.gd",
    "types":["movie","tv","anime"],
    "source_reader_origins":["https://watch.corsflix.net","https://corsflix.gd"],
    "scripted_request_mining":True,
    "document_request_mining":True,
    "new_strategy_id":"document_request_contract_mining_v1",
    "experiment_failure_class":"chain_terminal_gap",
    "user_agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
}
text=mod.apply(BASE,options=options,context={"provider_id":"corsflix"})
assert "/* STARTFIX:PROVIDER.GENERIC.SOURCE_OWNED_NAMED_READER.RUNTIME.V1 */" in text
assert "/* CLOSEFIX:PROVIDER.GENERIC.SOURCE_OWNED_NAMED_READER.RUNTIME.V1 */" in text
assert "NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5:" in text
assert "function sourceOwnedMoviePageIdentity" in text
assert "function sourceOwnedNamedReaderRecovery" in text
marker = '})(typeof globalThis!=="undefined"?globalThis:this,'
marker_at = text.rfind(marker)
assert marker_at >= 0, "generated runtime config missing"
config, _ = json.JSONDecoder().raw_decode(text, marker_at + len(marker))
assert config["sourceReaderOrigins"] == options["source_reader_origins"], config.get("sourceReaderOrigins")
assert text.rstrip().endswith("/* END NIAKVIO_PROVIDER */")
# Idempotent reapply keeps one owned block.
again=mod.apply(text,options=options,context={"provider_id":"corsflix"})
assert again.count("/* STARTFIX:PROVIDER.GENERIC.SOURCE_OWNED_NAMED_READER.RUNTIME.V1 */")==1

bad=dict(options)
bad.pop("source_reader_origins")
try:
    mod.apply(BASE,options=bad,context={"provider_id":"corsflix"})
except ValueError as exc:
    assert "source_reader_origins" in str(exc),exc
else:
    raise AssertionError("missing source reader origins accepted")

bad=dict(options)
bad["provider"]="other"
try:
    mod.apply(BASE,options=bad,context={"provider_id":"corsflix"})
except ValueError as exc:
    assert "mismatch" in str(exc),exc
else:
    raise AssertionError("provider mismatch accepted")

# The reusable Lego is neutral until a provider override references it.
scope_spec=importlib.util.spec_from_file_location("materialization_scope",ROOT/"scripts/select_provider_materialization_scope.py")
assert scope_spec and scope_spec.loader
scope_mod=importlib.util.module_from_spec(scope_spec)
scope_spec.loader.exec_module(scope_mod)
lego_path="scripts/provider_patches/source_owned_named_reader_runtime_v1.py"
mode,providers,reasons=scope_mod.classify([lego_path],{},{})
assert mode=="none" and providers==[],(mode,providers,reasons)
assert any(reason.startswith("unused-generic-patch:") for reason in reasons),reasons
overrides={"provider-overrides.json":{"provider_patches":{"corsflix":{"provider_lego_scripts":[lego_path]}}}}
mode,providers,reasons=scope_mod.classify([lego_path],{},overrides)
assert mode=="providers" and providers==["corsflix"],(mode,providers,reasons)

print("Source-owned named reader Provider v3 Lego contract passed")
