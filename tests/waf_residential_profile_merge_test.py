#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
# This test loads the production renderer with spec_from_file_location.
# Python does not add that module's directory to sys.path, so its sibling
# census_media_observation_history import failed before any WAF diagnostic ran.
sys.path.insert(0, str(ROOT / "scripts"))

spec=importlib.util.spec_from_file_location("merge_residential", ROOT/"scripts/merge_waf_network_profiles.py")
assert spec and spec.loader
merge=importlib.util.module_from_spec(spec)
spec.loader.exec_module(merge)

spec2=importlib.util.spec_from_file_location("render_census", ROOT/"scripts/render_provider_census_status.py")
assert spec2 and spec2.loader
render=importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(render)

baseline={
    "rows":[{
        "provider":"allwish",
        "lane":"movie",
        "outcome":"browser_challenge_persisted",
        "clientProfileMatrix":[
            {"profile":"github-default-browser","outcome":"browser_challenge_persisted"},
            {"profile":"nuvio-tv-ua-browser","outcome":"browser_challenge_persisted"},
        ],
        "directHttpProfile":{"profile":"nuvio-tv-direct-http-approx","outcome":"direct_http_challenge_persisted"},
        "okHttpJvmProfile":{"profile":"nuvio-tv-okhttp-jvm","outcome":"okhttp_jvm_challenge_persisted"},
    }]
}
residential={
    "rows":[{
        "provider":"allwish",
        "lane":"movie",
        "outcome":"browser_content_reached",
        "clientProfileMatrix":[
            {"profile":"github-default-browser","outcome":"browser_content_reached","attempts":[{"status":200}]},
            {"profile":"nuvio-tv-ua-browser","outcome":"browser_content_reached","attempts":[{"status":200}]},
        ],
        "directHttpProfile":{"profile":"nuvio-tv-direct-http-approx","outcome":"direct_http_content_reached","attempts":[{"status":200}]},
        "okHttpJvmProfile":{"profile":"nuvio-tv-okhttp-jvm","outcome":"okhttp_jvm_content_reached","attempts":[{"status":200}]},
        "desktopOkHttpJvmProfile":{"profile":"nuvio-desktop-okhttp-jvm","outcome":"okhttp_jvm_content_reached","attempts":[{"status":200}]},
        "privateExitNodeName":"must-never-survive",
        "publicIp":"203.0.113.123",
    }]
}
merged=merge.merge_profiles(baseline,residential)
row=merged["rows"][0]
profile=row["residentialExitNodeProfile"]
assert profile["profile"]=="tailscale-residential-exit",profile
assert profile["okHttpJvmProfile"]["outcome"]=="okhttp_jvm_content_reached",profile
assert profile["desktopOkHttpJvmProfile"]["outcome"]=="okhttp_jvm_content_reached",profile
serialized=repr(merged)
assert "must-never-survive" not in serialized
assert "203.0.113.123" not in serialized
privacy=merged["residentialExitNodeEvidence"]["privacy"]
assert privacy["exitNodeNamePersisted"] is False
assert privacy["residentialPublicIpPersisted"] is False

diag=render.harness_transport_diagnostic(merged,"allwish")
assert diag["classification"]=="residential-exit-native-reachable",diag
assert render.browser_harness_status(merged,"allwish")=="HARNESS MISMATCH"


# Residential evidence is differential only. If GitHub native-like transport
# already reached content, the classification stays native-policy-reachable.
already_native={
    "rows":[{
        "provider":"already-native","lane":"movie","outcome":"browser_content_reached",
        "clientProfileMatrix":[
            {"profile":"github-default-browser","outcome":"browser_content_reached"},
            {"profile":"nuvio-tv-ua-browser","outcome":"browser_content_reached"},
        ],
        "directHttpProfile":{"outcome":"direct_http_content_reached"},
        "okHttpJvmProfile":{"outcome":"okhttp_jvm_content_reached"},
    }]
}
already_native_res={
    "rows":[{
        "provider":"already-native","lane":"movie","outcome":"browser_content_reached",
        "clientProfileMatrix":[
            {"profile":"github-default-browser","outcome":"browser_content_reached"},
            {"profile":"nuvio-tv-ua-browser","outcome":"browser_content_reached"},
        ],
        "directHttpProfile":{"outcome":"direct_http_content_reached"},
        "okHttpJvmProfile":{"outcome":"okhttp_jvm_content_reached"},
    }]
}
diag_same=render.harness_transport_diagnostic(
    merge.merge_profiles(already_native,already_native_res),
    "already-native",
)
assert diag_same["classification"]=="native-policy-reachable",diag_same

browser_only={
    "rows":[{
        "provider":"browser-only","lane":"anime","outcome":"browser_content_reached",
        "clientProfileMatrix":[
            {"profile":"github-default-browser","outcome":"browser_content_reached"},
            {"profile":"nuvio-tv-ua-browser","outcome":"browser_content_reached"},
        ],
        "directHttpProfile":{"outcome":"direct_http_challenge_persisted"},
        "okHttpJvmProfile":{"outcome":"okhttp_jvm_challenge_persisted"},
    }]
}
diag_browser=render.harness_transport_diagnostic(
    merge.merge_profiles(browser_only,browser_only),
    "browser-only",
)
assert diag_browser["classification"]=="browser-profile-only",diag_browser

blocked=merge.merge_profiles(
    baseline,
    {"rows":[{
        "provider":"allwish","lane":"movie","outcome":"browser_challenge_persisted",
        "clientProfileMatrix":[
            {"profile":"github-default-browser","outcome":"browser_challenge_persisted"},
            {"profile":"nuvio-tv-ua-browser","outcome":"browser_challenge_persisted"},
        ],
        "directHttpProfile":{"profile":"nuvio-tv-direct-http-approx","outcome":"direct_http_challenge_persisted"},
        "okHttpJvmProfile":{"profile":"nuvio-tv-okhttp-jvm","outcome":"okhttp_jvm_challenge_persisted"},
    }]}
)
diag2=render.harness_transport_diagnostic(blocked,"allwish")
assert diag2["classification"]=="residential-exit-all-challenged",diag2
assert render.browser_harness_status(blocked,"allwish")=="HARNESS/ENV BLOCKED"

fallback=merge.mark_residential_unavailable(baseline,reason="tailscale-connect-failed")
assert fallback["residentialExitNodeEvidence"]["available"] is False
assert fallback["residentialExitNodeEvidence"]["reason"]=="tailscale-connect-failed"
dataplane=merge.mark_residential_unavailable(baseline,reason="exit-selected-public-internet-unavailable")
assert dataplane["residentialExitNodeEvidence"]["available"] is False
assert dataplane["residentialExitNodeEvidence"]["reason"]=="exit-selected-public-internet-unavailable"
serialized_fallback=repr(fallback)
assert "203.0.113.123" not in serialized_fallback
assert render.harness_transport_diagnostic(fallback,"allwish")["classification"]=="github-all-transports-challenged"

print("WAF private residential exit evidence merge contract passed")
