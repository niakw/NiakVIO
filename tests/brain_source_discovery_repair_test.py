#!/usr/bin/env python3
from __future__ import annotations

import copy
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "brain_oracles"))

import brain_source_discovery_repair as bridge  # noqa: E402


def fake_discovery(provider, site_base, fixtures, *, page_template, tv_page_template, max_sources, max_probes, timeout, fetcher):
    assert site_base.startswith("https://")
    assert fixtures and fixtures[0]["mediaType"] in {"movie", "tv"}
    template = site_base + "/api/source?tmdb={tmdbId}&season={season}&episode={episode}"
    return {
        "schemaVersion": 1,
        "kind": "brain-provider-source-discovery",
        "providerId": provider,
        "discoveredSourceCount": 2,
        "testedSourceCount": 2,
        "workingSources": [{"template": template, "host": "demo.test"}],
        "failedSources": [{"template": site_base + "/dead", "host": "demo.test"}],
        "recommendedSourceTemplates": [template],
        "fixtures": [
            {
                "fixture": {"tmdbId": fixtures[0]["tmdbId"], "mediaType": fixtures[0]["mediaType"]},
                "pageStatus": 200,
                "pageIdentityVerified": True,
                "discoveredSources": 2,
                "testedSources": 2,
                "workingSources": 1,
            }
        ],
        "suggestedLego": {
            "script": bridge.LEGO_SCRIPT,
            "options": {
                "provider": provider,
                "name": provider.title(),
                "siteBase": site_base,
                "pageTemplate": page_template,
                "tvPageTemplate": tv_page_template,
                "sourceTemplates": [template],
                "maxSources": 4,
                "maxStreams": 3,
                "timeoutMs": timeout * 1000,
            },
        },
        "validatedRepair": False,
    }


def main() -> int:
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        overrides_path = tmp / "provider-overrides.json"
        hubs_path = tmp / "provider-hubs.json"
        health_config_path = tmp / "health-config.json"
        overrides = {
            "schema_version": 1,
            "provider_patches": {
                "demo-pass": {
                    "official_site": "https://demo.test",
                    "published_types": ["movie", "tv"],
                    "learned_routes": ["/watch/movie/{tmdbId}", "/watch/tv/{tmdbId}/{season}/{episode}"],
                    "notes": ["keep me"],
                },
                "demo-fail": {
                    "official_site": "https://demo.test",
                    "published_types": ["movie", "tv"],
                    "learned_routes": ["/movies/{tmdbId}-{slug}"],
                },
                "already-lego": {
                    "official_site": "https://demo.test",
                    "published_types": ["movie"],
                    "provider_lego_scripts": ["scripts/provider_patches/custom_runtime_v1.py"],
                },
            },
        }
        overrides_path.write_text(json.dumps(overrides), encoding="utf-8")
        hubs_path.write_text(json.dumps({"providers": {}}), encoding="utf-8")
        fixtures = {
            "fixtures": {
                "movie": [{"label": "Interstellar", "tmdbId": "157336", "mediaType": "movie", "title": "Interstellar", "year": 2014}],
                "tv": [{"label": "The Last of Us", "tmdbId": "100088", "mediaType": "tv", "title": "The Last of Us", "year": 2023, "season": 1, "episode": 1}],
                "anime": [{"label": "Anime", "tmdbId": "280049", "mediaType": "anime", "title": "Anime", "season": 1, "episode": 1}],
            }
        }
        health_config_path.write_text(json.dumps(fixtures), encoding="utf-8")

        # Options/template selection from learned routes and fallback defaults.
        patch = overrides["provider_patches"]["demo-pass"]
        assert bridge.select_fixtures(fixtures["fixtures"], ["movie", "tv"])[0]["tmdbId"] == "157336"
        assert bridge.select_fixtures(fixtures["fixtures"], ["anime"])[0]["mediaType"] == "tv"
        assert bridge.page_templates_for(patch, ["movie", "tv"]) == (
            "/watch/movie/{tmdbId}",
            "/watch/tv/{tmdbId}/{season}/{episode}",
        )
        fallback_movie, fallback_tv = bridge.page_templates_for(overrides["provider_patches"]["demo-fail"], ["movie", "tv"])
        assert fallback_movie == "/movies/{tmdbId}?streaming=true"
        assert fallback_tv == "/tv/{tmdbId}?streaming=true"
        assert bridge.search_template_for({"learned_routes": ["/?s={query}", "/?q={query}"]}) == "/?s={query}"
        assert bridge.search_template_for(patch) == ""

        materialize_calls: list[list[str]] = []
        snapshot_during_rollback_materialize: dict[str, dict] = {}

        def materialize(provider_ids):
            materialize_calls.append(list(provider_ids))
            current = json.loads(overrides_path.read_text(encoding="utf-8"))
            snapshot_during_rollback_materialize[str(len(materialize_calls))] = copy.deepcopy(current["provider_patches"])

        health_calls: list[list[str]] = []

        def health_runner(command, *, cwd, env, timeout, capture_output, text):
            if "health_check.mjs" in " ".join(command):
                health_calls.append(list(command))
                output = Path(env["NUVIO_HEALTH_OUTPUT"])
                output.mkdir(parents=True, exist_ok=True)
                (output / "health-results.json").write_text(json.dumps({"results": []}), encoding="utf-8")
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        fetched = {"closed": 0}

        class FakeFetcher:
            def fetch(self, url, headers=None):
                return {"ok": True, "status": 200, "url": url, "body": "", "contentType": "text/html"}

            def close(self):
                fetched["closed"] += 1

        report = bridge.run_batch_source_discovery(
            ["demo-pass", "demo-fail", "already-lego", "unknown"],
            tmp / "work",
            overrides_path=overrides_path,
            hubs_path=hubs_path,
            health_config_path=health_config_path,
            materialize_fn=materialize,
            fetcher_factory=FakeFetcher,
            discovery_fn=fake_discovery,
            health_runner=health_runner,
            health_checker=lambda health, provider: provider == "demo-pass",
            log=lambda line: None,
        )
        assert report["acceptedProviders"] == ["demo-pass"], report
        assert report["rolledBackProviders"] == ["demo-fail"], report
        assert report["attemptedProviders"] == ["demo-pass", "demo-fail"], report["attemptedProviders"]
        assert fetched["closed"] == 2
        assert len(materialize_calls) == 2, materialize_calls
        assert set(materialize_calls[0]) == {"demo-pass", "demo-fail"}
        assert materialize_calls[1] == ["demo-fail"]
        # During the rollback materialize, demo-fail must already be restored.
        restored_snapshot = snapshot_during_rollback_materialize["2"]
        assert restored_snapshot["demo-fail"] == overrides["provider_patches"]["demo-fail"]
        assert "provider_lego_scripts" not in restored_snapshot["demo-fail"]
        assert "provider_lego_options" not in restored_snapshot["demo-fail"]

        final = json.loads(overrides_path.read_text(encoding="utf-8"))
        kept = final["provider_patches"]["demo-pass"]
        assert kept["provider_lego_scripts"] == [bridge.LEGO_SCRIPT]
        options = kept["provider_lego_options"][bridge.LEGO_SCRIPT]
        assert options["provider"] == "demo-pass"
        assert options["siteBase"] == "https://demo.test"
        assert options["pageTemplate"] == "/watch/movie/{tmdbId}"
        assert options["sourceTemplates"] == ["https://demo.test/api/source?tmdb={tmdbId}&season={season}&episode={episode}"]
        assert kept["notes"] == ["keep me"]
        assert final["provider_patches"]["already-lego"]["provider_lego_scripts"] == [
            "scripts/provider_patches/custom_runtime_v1.py"
        ]
        assert "unknown" not in final["provider_patches"]
        assert health_calls and health_calls[0][-1] == "--deep"
        assert report["healthOk"] is True

        # Synthetic Brain accepted row is durable without a generated program.
        row = bridge.synthetic_accepted_row("demo-pass", report["proposals"][-1])
        assert row["source"] == "brain-source-discovery"
        assert row["v3ProgramPersistence"]["status"] == "compiled"
        assert row["acceptedProgram"] == {}

        # Health failure rolls back every prepared provider and rematerializes baseline.
        overrides_path.write_text(json.dumps(overrides), encoding="utf-8")
        materialize_calls.clear()
        failed_health = bridge.run_batch_source_discovery(
            ["demo-pass"],
            tmp / "work-fail",
            overrides_path=overrides_path,
            hubs_path=hubs_path,
            health_config_path=health_config_path,
            materialize_fn=materialize,
            fetcher_factory=FakeFetcher,
            discovery_fn=fake_discovery,
            health_runner=health_runner,
            health_checker=lambda health, provider: False,
            log=lambda line: None,
        )
        assert failed_health["acceptedProviders"] == []
        assert failed_health["rolledBackProviders"] == ["demo-pass"]
        assert materialize_calls == [["demo-pass"], ["demo-pass"]]
        assert json.loads(overrides_path.read_text(encoding="utf-8")) == overrides

        # Existing discovery Lego is not overwritten.
        overrides_path.write_text(json.dumps({
            "provider_patches": {
                "demo-pass": {
                    "official_site": "https://demo.test",
                    "published_types": ["movie"],
                    "provider_lego_scripts": [bridge.LEGO_SCRIPT],
                    "provider_lego_options": {bridge.LEGO_SCRIPT: {"provider": "demo-pass", "keep": True}},
                }
            }
        }), encoding="utf-8")
        before = overrides_path.read_text(encoding="utf-8")
        skipped = bridge.run_batch_source_discovery(
            ["demo-pass"], tmp / "work-skip",
            overrides_path=overrides_path, hubs_path=hubs_path, health_config_path=health_config_path,
            materialize_fn=materialize, discovery_fn=fake_discovery, health_runner=health_runner,
            log=lambda line: None,
        )
        assert skipped["attemptedProviders"] == []
        assert overrides_path.read_text(encoding="utf-8") == before

    print("brain source discovery bridge tests ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
