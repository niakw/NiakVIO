#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
module_path = ROOT / "scripts/prepare_native_reader_acceptance.py"
spec = importlib.util.spec_from_file_location("prepare_native_reader_acceptance", module_path)
mod = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(mod)
from current_provider_scope import projection_active_provider_ids


def source(client: str) -> str:
    return f'''package example\n\nimport android.util.Log\nimport androidx.test.platform.app.InstrumentationRegistry\nimport org.junit.Test\n\nclass Sample {{\n    private fun b64(v: Any?) = ""\n    private fun hostOnly(v: String) = ""\n    private fun probeTransport(url: String, headers: Map<String,String>?) = TODO()\n\n    @Test\n    fun run() {{\n        val fixtureSlug = "interstellar"\n        val provider = object {{ val id = "MOVIESDRIVE" }}\n        val rows = emptyList<dynamic>()\n                rows.take(3).forEachIndexed {{ index, row ->\n                    emit("FIELD_NATIVE_ROW client={client} fixture=$fixtureSlug provider64=${{b64(provider.id)}} index=$index")\n                }}\n                rows.firstOrNull()?.let {{ row ->\n                    val probe = probeTransport(row.url, row.headers)\n                    emit("FIELD_NATIVE_TRANSPORT client={client} fixture=$fixtureSlug provider64=${{b64(provider.id)}} state=${{probe.state}} kind=${{probe.kind}} status=${{probe.status}} content_type64=${{b64(probe.contentType)}} extm3u=${{probe.extm3u}} audio_track_count=${{probe.audioTrackCount}} audio_track_languages64=${{b64(probe.audioTrackLanguages)}} subtitle_track_count=${{probe.subtitleTrackCount}} subtitle_track_languages64=${{b64(probe.subtitleTrackLanguages)}} audio_variant_matrix64=${{b64(probe.audioVariantMatrix)}} subtitle_variant_matrix64=${{b64(probe.subtitleVariantMatrix)}} variant_heights64=${{b64(probe.variantHeights)}} variant_codecs64=${{b64(probe.variantCodecs)}} duration_seconds=${{probe.durationSeconds ?: 0.0}} host64=${{b64(probe.host)}} media_hint64=${{b64(probe.mediaHint)}}")\n                }}\n    }}\n    private fun emit(v: String) {{}}\n}}\n'''


out = mod.reader_source(source("tv"), "tv", 137, "all")
assert "rows.take(" not in out
assert out.count("rows.forEachIndexed") >= 2
# The acceptance generator must exercise Nuvio's production player path. A
# test-only PlayerPlaybackNetworking/ExoPlayer stack would create a second reader
# implementation and can disagree with the real application.
for required in ("Screen.Player.createRoute", "NuvioNavHost", "LastPlaybackDiagnostics"):
    assert required in out, required
assert "PlayerPlaybackNetworking.createDataSourceFactory(context, headers)" not in out
assert "ExoPlayer.Builder(context)" not in out
assert out.index("val reader = probeNativePlayer") < out.index("val transport = probeTransport")

sampled = mod.reader_source(source("tv"), "tv", 137, 2)
assert "rows.take(2).forEachIndexed" in sampled
assert "rows.take(3).forEachIndexed" in sampled

# Curated fixture scope fails closed when no curated provider remains in the
# manifest; an explicit provider id stays available for targeted diagnosis.
try:
    mod.select_providers("manifest.json", "sinners-2025", "fixture")
except SystemExit as error:
    assert "selected no providers" in str(error)
else:
    raise AssertionError("empty curated fixture scope must fail closed")
explicit = mod.select_providers("manifest.json", "sinners-2025", "anime-sama")
assert [str(row["id"]).casefold() for row in explicit] == ["anime-sama"]

# Canonical release acceptance is exhaustive over the active Global+France
# projection union, not the wider visible catalogue. Disabled providers remain
# repair/diagnostic evidence and must not become release-certification rows.
manifest_all = []
for native_manifest in ("manifest.json", "vf/manifest.json"):
    rows = [
        row for row in mod.client_prepare.manifest_providers(native_manifest)
        if bool(row.get("enabled"))
    ]
    manifest_all.extend(rows)
manifest_ids = {str(row["id"]).strip().casefold().replace("_", "-") for row in manifest_all}
assert manifest_ids == projection_active_provider_ids(), (
    len(manifest_ids), len(projection_active_provider_ids())
)
for native_manifest in ("manifest.json", "vf/manifest.json"):
    for slug, media_type in (
        ("interstellar", "movie"),
        ("breaking-bad-s01e01", "tv"),
        ("jujutsu-kaisen-s01e01", "anime"),
    ):
        selected = mod.select_providers(native_manifest, slug, "declared-type")
        assert all(media_type in row.get("supportedTypes", []) for row in selected), (native_manifest, slug, media_type)
        assert all(bool(row.get("enabled")) for row in selected), (native_manifest, slug, "release scope contains disabled provider")
        assert len({str(row["id"]).casefold() for row in selected}) == len(selected)

# The explicit all mode remains available for manual diagnostics, including the
# wider visible Global catalogue when that manifest is explicitly requested.
visible_all = mod.client_prepare.manifest_providers("manifest.json")
selected_all = mod.select_providers("manifest.json", "interstellar", "all")
assert len(selected_all) == len(visible_all)

config = json.loads((ROOT / ".github/triggers/nuvio-client-lab.json").read_text(encoding="utf-8"))
acceptance = config["native_reader_acceptance"]
assert acceptance["provider_scope"] == "declared-type"
assert acceptance["one_fixture_per_type_per_provider"] is True
assert acceptance["fixture_by_type"] == {
    "movie": "interstellar",
    "tv": "breaking-bad-s01e01",
    "anime": "jujutsu-kaisen-s01e01",
}
assert acceptance["include_disabled"] is False
assert acceptance["publication_requires_fresh_reader_proof"] is True
assert config["provider_timeout_ms"] == 25000
assert config["retry_provider_timeouts"] is False
for suite in ("scripts/run_native_corpus_tv_suite.sh", "scripts/run_native_corpus_mobile_suite.sh"):
    text = (ROOT / suite).read_text(encoding="utf-8")
    assert "CONFIGURED_ACCEPTANCE_PROVIDER_SCOPE" in text
    assert 'if [[ -z "$PROVIDER_SCOPE" || "$PROVIDER_SCOPE" = "all" ]]; then PROVIDER_SCOPE="fixture"; fi' not in text

b64 = lambda value: __import__("base64").urlsafe_b64encode(value.encode()).decode().rstrip("=")
with tempfile.TemporaryDirectory() as tmp:
    log = Path(tmp) / "reader.log"
    lines = [
        "FIELD_NATIVE_CORPUS_BEGIN client=tv fixture=interstellar title64=x providers=1",
        f"FIELD_NATIVE_RESULT client=tv fixture=interstellar provider64={b64('MOVIESDRIVE')} request_type=movie enabled=true duration_ms=1 count=9",
    ]
    for index in range(3):
        lines.append(f"FIELD_NATIVE_PLAYER client=tv fixture=interstellar provider64={b64('MOVIESDRIVE')} request_type=movie index={index} state=error")
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Explicitly isolate both modes. GitHub's provider pipeline itself runs as a
    # pull_request, so inheriting its environment here would make the synthetic
    # deep assertion silently exercise the PR floor instead.
    deep_env = dict(os.environ, GITHUB_EVENT_NAME="push")
    pr_env = dict(os.environ, GITHUB_EVENT_NAME="pull_request")

    failed = subprocess.run(
        ["node", str(ROOT / "scripts/gate_native_reader_coverage.cjs"), "--streams", "all", str(log)],
        cwd=ROOT, text=True, capture_output=True, env=deep_env,
    )
    assert failed.returncode == 1, failed.stdout + failed.stderr
    assert "returned=9" in failed.stdout and "played=3" in failed.stdout
    assert "ci_mode=deep" in failed.stdout

    # PR acceptance has exactly one bounded canonical coverage floor: two native
    # reads for a route when at least two streams exist. Deep/manual remains all.
    pr_bounded = subprocess.run(
        ["node", str(ROOT / "scripts/gate_native_reader_coverage.cjs"), "--streams", "all", str(log)],
        cwd=ROOT, text=True, capture_output=True, env=pr_env,
    )
    assert pr_bounded.returncode == 0, pr_bounded.stdout + pr_bounded.stderr
    assert "ci_mode=pr-bounded" in pr_bounded.stdout
    assert "pr_stream_limit=2" in pr_bounded.stdout
    assert "expected_played=2 played=3" in pr_bounded.stdout

    sampled_pass = subprocess.run(
        ["node", str(ROOT / "scripts/gate_native_reader_coverage.cjs"), "--streams", "3", str(log)],
        cwd=ROOT, text=True, capture_output=True, env=deep_env,
    )
    assert sampled_pass.returncode == 0, sampled_pass.stdout + sampled_pass.stderr
    assert "expected_played=3 played=3" in sampled_pass.stdout

    for index in range(3, 9):
        lines.append(f"FIELD_NATIVE_PLAYER client=tv fixture=interstellar provider64={b64('MOVIESDRIVE')} request_type=movie index={index} state=error")
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    passed = subprocess.run(
        ["node", str(ROOT / "scripts/gate_native_reader_coverage.cjs"), "--streams", "all", str(log)],
        cwd=ROOT, text=True, capture_output=True, env=deep_env,
    )
    assert passed.returncode == 0, passed.stdout + passed.stderr
    assert "expected_played=9 played=9" in passed.stdout


    # A terminal count is not sufficient if indices do not belong to the result.
    base = [
        "FIELD_NATIVE_CORPUS_BEGIN client=tv fixture=synthetic providers=1",
        f"FIELD_NATIVE_RESULT client=tv fixture=synthetic provider64={b64('synthetic')} request_type=movie count=2",
        f"FIELD_NATIVE_PLAYER client=tv fixture=synthetic provider64={b64('synthetic')} request_type=movie index=0",
        f"FIELD_NATIVE_PLAYER client=tv fixture=synthetic provider64={b64('synthetic')} request_type=movie index=1",
    ]
    def check_coverage(events, expected, reason=None):
        log.write_text("\n".join(events) + "\n", encoding="utf-8")
        checked = subprocess.run(
            ["node", str(ROOT / "scripts/gate_native_reader_coverage.cjs"), "--streams", "all", str(log)],
            cwd=ROOT, text=True, capture_output=True, env=deep_env,
        )
        assert checked.returncode == expected, checked.stdout + checked.stderr
        if reason:
            assert reason in checked.stdout, checked.stdout

    check_coverage(base, 0)
    check_coverage(base + [base[2]], 0)
    for malformed in ("", "index=-1", "index=0.5", "index=0x0"):
        check_coverage([*base[:2], base[2].replace("index=0", malformed), base[3]], 1, "invalid_player_index")
    check_coverage([*base[:3], base[3].replace("index=1", "index=9")], 1, "player_index_out_of_range")
    check_coverage(base + [base[2].replace("request_type=movie", "request_type=tv")], 1, "player_without_result")
    check_coverage(base + [base[1].replace("count=2", "count=1")], 1, "conflicting_returned_count")
    check_coverage(base + [base[0].replace("providers=1", "providers=2")], 1, "conflicting_provider_count")
    check_coverage([base[0], base[1].replace("count=2", "count=NaN")], 1, "invalid_returned_count")
    check_coverage([base[0], base[1].replace("count=2", "")], 1, "invalid_returned_count")
    check_coverage(base + [base[1].replace("fixture=synthetic", "fixture=other").replace("count=2", "count=0")], 1, "provider_without_corpus")
    check_coverage([base[0], base[1].replace("count=2", "count=0")], 0)

print("native reader acceptance tests passed: one-fixture-per-declared-type=true pr_stream_floor=2 deep_streams=all production_player=true")
