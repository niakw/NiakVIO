#!/usr/bin/env python3
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
manifest=json.loads((ROOT/"manifest.json").read_text(encoding="utf-8"))
active_ids={str(row.get("id") or "").casefold() for row in manifest.get("scrapers", [])}
if "coflix" not in active_ids and "animesultra" not in active_ids:
    print("Coflix and AnimesUltra archived from active catalogue; runtime contract skipped")
    raise SystemExit(0)
ov=json.loads((ROOT/"provider-overrides.json").read_text(encoding="utf-8"))["provider_patches"]
co=(ROOT/"scripts/provider_patches/coflix_runtime_v1.py").read_text(encoding="utf-8")
au=(ROOT/"scripts/provider_patches/animesultra_runtime_v1.py").read_text(encoding="utf-8")
assert "NIAKVIO_COFLIX_RUNTIME_V1" in co
for needle in ("/ajax/search/suggest?keyword=","/ajax/episode/list-episode?movieId=","/ajax/episode/player?episode_id=","_crawlDirectMedia"):
    assert needle in co, needle
assert "arm.haglund.dev" not in co
assert "NIAKVIO_ANIMESULTRA_RUNTIME_V1" in au
for needle in ("/index.php?do=search&subaction=search&story=","/engine/ajax/full-story.php?newsId=","content_player_","video.sibnet.ru/shell.php?videoid=","_crawlDirectMedia"):
    assert needle in au, needle
assert "arm.haglund.dev" not in au
assert ov["coflix"]["provider_lego_scripts"] == ["scripts/provider_patches/coflix_runtime_v1.py"]
assert ov["animesultra"]["provider_lego_scripts"] == ["scripts/provider_patches/animesultra_runtime_v1.py"]
assert "api_recipe" not in ov["animesultra"]
assert "candidate_api_recipe" not in ov["animesultra"]
assert ov["animesultra"]["learned_routes"] == ["/index.php?do=search&subaction=search&story={query}", "/engine/ajax/full-story.php?newsId={id}"]
assert ov["animesultra"]["source_runtime_family"] == "dle-full-story-sibnet"
assert ov["animesultra"]["provider_lego_options"]["scripts/provider_patches/animesultra_runtime_v1.py"]["base"] == "https://v2.animesultra.org"
assert '"base":"https://v2.animesultra.org"' in au
print("Coflix and AnimesUltra provider runtime contracts passed")
