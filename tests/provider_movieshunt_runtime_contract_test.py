#!/usr/bin/env python3
from pathlib import Path
import json
import subprocess
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
v1_src = (ROOT / "scripts/provider_patches/movieshunt_runtime_v1.py").read_text(encoding="utf-8")
v2_src = (ROOT / "scripts/provider_patches/movieshunt_runtime_v2.py").read_text(encoding="utf-8")
ov = json.loads((ROOT / "provider-overrides.json").read_text(encoding="utf-8"))["provider_patches"]["movieshunt"]
hubs = json.loads((ROOT / "provider-hubs.json").read_text(encoding="utf-8"))["providers"]["movieshunt"]

for needle in (
    "NIAKVIO_MOVIESHUNT_RUNTIME_V1",
    "/?s=",
    "abhilinks",
    "hubcloud",
    "vcloud",
    "fsl-buckets",
    "NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1",
    "/search.html?q=",
    "/lookup.php?q=",
    "dynamicLookup",
    "post_title",
    "permalink",
    ".html",
):
    assert needle.lower() in v1_src.lower(), needle
for needle in (
    "NIAKVIO_MOVIESHUNT_RUNTIME_V2",
    "mhJsonLinks",
    "mhDeadDirect",
    "mhHubcloud",
    "mhTboxRows",
    "resolveV2",
    "star.server-7.workers.dev",
    r"pixeldrain\.dev\/u\/",
    "_crawlDirectMedia([url],referer,3)",
):
    assert needle.lower() in v2_src.lower(), needle

site = ov["official_site"].rstrip('/')
origin = urlsplit(site)
assert origin.scheme == 'https' and origin.hostname in hubs['allowed_terminal_hosts']
assert not origin.username and not origin.password and not origin.query and not origin.fragment
assert hubs["direct"] == site + '/'
assert hubs["direct_authority"] == "explicit_current"
assert ov["provider_lego_scripts"] == ["scripts/provider_patches/movieshunt_runtime_v2.py"]
opts = ov["provider_lego_options"]["scripts/provider_patches/movieshunt_runtime_v2.py"]
assert opts["base"] == site
assert int(opts["maxStreams"]) == 40
assert ov["learned_routes"] == ["/search.html?q={query}", "/?s={query}"], ov["learned_routes"]
# A retained request recipe may use an explicitly approved mirror while the
# current runtime origin advances through domain refresh.
request_origin = urlsplit(ov["search_request_plan"][0]["base"])
assert request_origin.scheme == 'https' and request_origin.hostname in hubs['allowed_terminal_hosts']
assert not request_origin.username and not request_origin.password
assert ov["search_request_plan"][0]["route"] == "/search.html?q={query}"
# JSON lookup is only a dynamic fallback on the actual host reached by the
# current /search.html response; it is not promoted as direct-domain authority.
assert "movieshunt.monster" not in ov["learned_routes"]
# Current live proof uses hubcloud.ist and needs one more bounded hop
# (HubCloud -> HuntPlay -> terminal HLS) than the old cx-only path.
assert r"hubcloud\.[a-z0-9.-]+\/(?:drive|video)\/" in v1_src
assert "_crawlDirectMedia([url],referer,3)" in v1_src
js=v1_src.split("WRAPPER = r'''",1)[1].split("'''",1)[0].replace("CONFIG_PLACEHOLDER","{}")
subprocess.run(["node","-e","new Function(process.argv[1]);",js],check=True)

print("MoviesHunt provider runtime/domain contract passed")
