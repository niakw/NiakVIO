#!/usr/bin/env python3
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
common=(ROOT/"scripts/provider_patches/anime_catalogue_runtime_common.py").read_text(encoding="utf-8")
# Verify the current shared runtime search contract, not a retired
# literal expression. Both provider-owned paths must be tried when a
# 200/empty response yields no catalogue candidates.
assert 'var paths=["/api/anime/search?q=","/api/animes/search?q="]' in common
assert 'for(var p=0;p<paths.length&&!found;p++)' in common
assert 'var data=await json(c.base+paths[p]+query)' in common
assert 'if(!rows.length)rows=arr(data&&data.animes)' in common
assert 'if(!rows.length)rows=arr(data&&data.data&&data.data.results)' in common
# An exact episode cannot be manufactured from season[0] / episode[0].
assert 'if(!season)return []' in common
assert 'if(!ep)return []' in common
over=json.loads((ROOT/"provider-overrides.json").read_text(encoding="utf-8"))
uhd=over["provider_patches"]["uhdmovies"]
assert uhd["published_types"]==["movie"], uhd.get("published_types")

vid=over["provider_patches"]["vidfast"]
assert vid["published_types"]==["movie","tv"], vid.get("published_types")
assert vid["provider_lego_scripts"]==["scripts/provider_patches/vidfast_runtime_v1.py"]
vidlego=(ROOT/"scripts/provider_patches/vidfast_runtime_v1.py").read_text(encoding="utf-8")
for token in ("NIAKVIO_VIDFAST_RUNTIME_V1", "c.bases", "/enc-vidfast?text=", "/dec-vidfast", '"X-CSRF-Token"', "genericCrawl"):
    assert token in vidlego, token
vidopts=vid["provider_lego_options"]["scripts/provider_patches/vidfast_runtime_v1.py"]
assert vidopts["bases"][0]["base"]=="https://vidfast.to", vidopts
assert vidopts["bases"][0]["movie"]=="/embed/movie/{id}", vidopts
assert vidopts["bases"][1]["base"]=="https://vidfast.vc", vidopts
assert vid["official_site"]=="https://vidfast.to", vid

yflix=over["provider_patches"]["yflix"]
assert yflix["provider_lego_scripts"]==["scripts/provider_patches/yflix_runtime_v1.py"]
assert "api_recipe" not in yflix and "candidate_api_recipe" not in yflix
yflixlego=(ROOT/"scripts/provider_patches/yflix_runtime_v1.py").read_text(encoding="utf-8")
for token in ("NIAKVIO_YFLIX_RUNTIME_V1", "/find?tmdb_id=", "/enc-movies-flix?text=", "/links/list?eid=", "/links/view?id=", "/dec-movies-flix", "/dec-rapid"):
    assert token in yflixlego, token

allanime=(ROOT/"scripts/provider_patches/allanime_site_runtime_v1.py").read_text(encoding="utf-8")
for token in ("f4662f4b7510b26795dd53ef824a0bf1740fbbc5d1273fab18222ac831bca8d0", "d405d0edd690624b66baba3068e0edc3ac90f1597d898a1ec8db4e5c43c00fec", "aaReq", "AES-GCM", "AES-CTR", '"https://api.mkissa.net/api"', '"https://mkissa.to"', '"https://allmanga.to"', '"https://youtu-chan.com"'):
    assert token in allanime, token

anikoto_cfg=over["provider_patches"]["anikototv"]
assert anikoto_cfg["provider_lego_scripts"]==["scripts/provider_patches/anikototv_runtime_v2.py"], anikoto_cfg.get("provider_lego_scripts")
assert "scripts/provider_patches/anikototv_runtime_v1.py" not in anikoto_cfg.get("provider_lego_options", {})

anikoto=(ROOT/"scripts/provider_patches/anikototv_runtime_v2.py").read_text(encoding="utf-8")
for token in ("NIAKVIO_ANIKOTOTV_RUNTIME_V3", "https://arm.haglund.dev/api/v2/themoviedb", "megaplay.buzz", "/stream/getSources?id=", "AES-CBC", "j&&j.enc", "await sourceFile(j)", '"semanticLanes": ["anime"]', "season:coord(rawSeason,1,0)"):
    assert token in anikoto, token
for stale in ("/ajax/anime/search", "/ajax/episode/list/", "/ajax/server/list", "/ajax/server?get="):
    assert stale not in anikoto, stale

anikoto_migration=(ROOT/"scripts/upgrade_provider_v3_batch_routes_v1.py").read_text(encoding="utf-8")
assert 'ANIKOTOTV = "scripts/provider_patches/anikototv_runtime_v2.py"' in anikoto_migration
for token in ('/api/v2/tmdb?id={tmdbId}&s={season}&e={episode}', '/stream/{identityKind}/{identityId}/{episode}/{mode}', '/stream/getSources?id={id}'):
    assert token in anikoto_migration, token
for stale in ('/search?keyword={query}', '/watch/{slug}', '/ajax/episode/list/{id}', '/ajax/server/list?servers={id}', '/ajax/server?get={id}'):
    assert stale not in anikoto_migration, stale

print("AnimeVOST-FR, UHDMovies, VidFast, YFlix, AllAnime and AniKotoTV capability contracts passed")
