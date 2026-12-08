#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "update_provider_device_results.py"
SYNC_PATH = ROOT / ".github" / "workflows" / "provider-results-readme-sync.yml"

spec = importlib.util.spec_from_file_location("provider_device_results", MODULE_PATH)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

source = MODULE_PATH.read_text(encoding="utf-8")
sync = SYNC_PATH.read_text(encoding="utf-8")
assert "- NATIVE - Device Corpus Tests" in sync
assert "github.event.workflow_run.name == 'NATIVE - Device Corpus Tests'" in sync
assert '"native-corpus-*-$RUN_ID"' in sync
active_body = source.split("def active_providers() -> list[dict[str, Any]]:", 1)[1].split("\ndef provider_proof_summary", 1)[0]
assert "projection_active_provider_rows()" in active_body
assert 'load_json(ROOT / "manifest.json"' not in active_body
assert "canonicalSupportedTypes" in active_body or "supportedTypes" in active_body
assert module.normalize_device("desktop", "desktop-native-corpus-macos-jujutsu-kaisen-s01e01-brain.json") == "desktop_macos"
assert module.normalize_device("desktop", "desktop-reader-darwin-interstellar-brain.json") == "desktop_macos"
assert module.normalize_device("desktop", "desktop-native-corpus-windows-interstellar-brain.json") == "desktop_windows"
assert module.normalize_device("desktop", "desktop-native-corpus-interstellar-brain.json") is None

module.active_providers = lambda: [
    {
        "id": "demo",
        "key": "demo",
        "name": "Demo",
        "logo": "",
        "types": ["movie"],
    }
]

results = {
    "updatedAt": "2026-08-27",
    "fixtures": {
        "demo-movie": {
            "label": "Demo Movie",
            "mediaType": "movie",
        }
    },
    "proofs": [
        {
            "provider": "demo",
            "fixture": "demo-movie",
            "mediaType": "movie",
            "devices": {
                "tv": {
                    "verifiedAt": "2026-08-27",
                    "runId": "123",
                    "source": "official-native-reader",
                }
            },
        }
    ],
}

rendered = module.render(results)

for label in ("TV", "Mobile Android", "Mobile iOS", "Desktop macOS", "Desktop Windows"):
    assert f"**{label}**" in rendered, label

assert "| 📺 **TV** | **1** | **1** | `2026-08-27` | ✅ Couvert par une preuve native |" in rendered
assert "| 🤖 **Mobile Android** | **0** | **0** | `—` | 🟡 Suivi actif · aucune preuve positive conservée |" in rendered
assert "| 🍎 **Mobile iOS** | **0** | **0** | `—` | 🟡 Suivi actif · aucune preuve positive conservée |" in rendered
assert "| 🖥️ **Desktop macOS** | **0** | **0** | `—` | 🟡 Suivi actif · aucune preuve positive conservée |" in rendered
assert "| 🪟 **Desktop Windows** | **0** | **0** | `—` | 🟡 Suivi actif · aucune preuve positive conservée |" in rendered
assert "📺 **TV** ✅" in rendered
assert "🤖 **Mobile Android** ✅" not in rendered
assert "🍎 **Mobile iOS** ✅" not in rendered
assert "fixtures de test" in rendered
assert "TESTING_NOTICE.md" in rendered
assert "DISCLAIMER.md" in rendered
assert "Fixtures de test réellement validées" in rendered
assert "Cadre des œuvres citées" in rendered


# Real artifact-shaped regression: a healthy official player is not, on its
# own, a provenance/transport/decoded-content proof. Synthetic logs test only
# the importer decision and NEVER certify a provider or media fixture.
import json
import tempfile

def native_log(join_complete: bool, visual_state: str, fixture: str = "demo-movie") -> str:
    return "\\n".join([
        "FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN provider=demo fixture=" + fixture
        + " client=tv exact_provider_bytes=true exact_stream_join=true"
        + " identity_matches=1 transport_verified=true complete="
        + str(join_complete).lower() + " blocking_stage="
        + ("none" if join_complete else "stream_identity_unverified"),
        "FIELD_NATIVE_CORPUS_COLLECTION_GATE fixture=" + fixture
        + " complete=true media_verified=1 player_terminals=1",
        "FIELD_NATIVE_VISUAL_TEMPORAL provider=demo fixture=" + fixture
        + " in_player_frames=2 state=" + visual_state,
    ]) + "\\n"

with tempfile.TemporaryDirectory(prefix="native-proof-publish-") as dirname:
    folder = Path(dirname)
    artifact = folder / "tv-native-corpus-demo-movie-brain.json"
    logs = folder / "tv-native-corpus-demo-movie.log"
    artifact.write_text(json.dumps({
        "evidenceComplete": True,
        "generatedAt": "2026-12-08T22:30:00Z",
        "observations": [{
            "observationLayer": "player", "failureClass": "healthy",
            "provider": "demo", "fixture": "demo-movie",
            "requestType": "movie", "client": "tv"
        }],
    }), encoding="utf-8")
    def fresh():
        return {"schemaVersion": 1, "fixtures": {}, "proofs": []}
    # Regression of the false HindMoviez import: healthy player + FAILED join.
    logs.write_text(native_log(False, "static_or_low_change"), encoding="utf-8")
    result = fresh()
    assert not module.merge_diagnostics(result, folder, "48172573874")
    assert result["proofs"] == []
    # In-player motion alone does not override an identity mismatch.
    logs.write_text(native_log(False, "changing_visible_scene_candidate"), encoding="utf-8")
    assert not module.merge_diagnostics(fresh(), folder, "48172573874")
    # Identity join alone does not override a static or uncertain video.
    logs.write_text(native_log(True, "static_or_low_change"), encoding="utf-8")
    assert not module.merge_diagnostics(fresh(), folder, "48172573874")
    logs.write_text(native_log(True, "transition_into_visible_scene_unverified"), encoding="utf-8")
    assert not module.merge_diagnostics(fresh(), folder, "48172573874")
    # A foreign fixture and conflicting duplicate join must fail closed.
    logs.write_text(native_log(True, "changing_visible_scene_candidate", "wrong-film"), encoding="utf-8")
    assert not module.merge_diagnostics(fresh(), folder, "48172573874")
    logs.write_text(native_log(True, "changing_visible_scene_candidate") +
                    native_log(False, "changing_visible_scene_candidate").splitlines()[0] + "\\n", encoding="utf-8")
    assert not module.merge_diagnostics(fresh(), folder, "48172573874")
    # Only the full independent evidence tuple qualifies for NEW imports.
    logs.write_text(native_log(True, "changing_visible_scene_candidate"), encoding="utf-8")
    result = fresh()
    assert module.merge_diagnostics(result, folder, "48172573874")
    assert len(result["proofs"]) == 1
    assert result["proofs"][0]["devices"]["tv"]["runId"] == "48172573874"
    logs.unlink()
    assert not module.merge_diagnostics(fresh(), folder, "48172573874")

print("provider device README coverage test passed")
