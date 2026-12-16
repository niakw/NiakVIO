#!/usr/bin/env python3
"""Official Android TV emulator -> Brain loop: exact SHA and zero authority."""
from __future__ import annotations
import importlib.util
import json
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "scripts/ingest_brain_android_tv_emulator.py"
spec = importlib.util.spec_from_file_location("brain_android_tv", SOURCE)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def report(provider="demo", *, selected=True, returned=0, complete=False, one_shot=False):
    return {
        "schemaVersion": 5, "evidenceComplete": complete,
        "officialClientSha": "c" * 40,
        "appSelectionObservations": [{
            "client": "tv", "provider": provider, "fixture": "jujutsu-kaisen-s01e01",
            "requestType": "anime", "eligible": selected,
            "rawUrl": "https://PRIVATE.example/should-not-leak",
        }],
        "nativeExecutionDiagnostics": [{
            "client": "tv", "provider": provider, "fixture": "jujutsu-kaisen-s01e01",
            "requestType": "anime", "failureClass": "provider_hard_timeout",
            "observedDurationMs": 25000, "configuredTimeoutMs": 25000,
            "proofAuthority": False, "publicationAuthority": False,
            "nativePlaybackAuthority": False, "providerJsMutationAllowed": False,
            "rawError": "https://PRIVATE.example/?token=SECRET",
        }],
        "quickJsPromiseControls": [{
            "client": "tv", "fixture": "jujutsu-kaisen-s01e01",
            "status": "promise_delivery_gap",
            "proofAuthority": False, "publicationAuthority": False,
            "nativePlaybackAuthority": False, "providerJsMutationAllowed": False,
            "headers": {"Authorization": "SECRET"},
        }],
        "prePlayerFetchHostOutcomes": [
            {
                "client": "tv", "provider": provider, "fixture": "jujutsu-kaisen-s01e01",
                "requestType": "anime", "source": "plugin-runtime-fetch-sequence",
                "phase": "provider-runtime-pre-player", "kind": "player-page",
                "sequence": 4, "host": "vidzy.live", "httpStatus": 522,
                "proofAuthority": False, "publicationAuthority": False,
                "nativePlaybackAuthority": False, "providerJsMutationAllowed": False,
                "url": "https://PRIVATE.example/embed?token=SECRET",
            },
            {
                "client": "tv", "provider": provider, "fixture": "jujutsu-kaisen-s01e01",
                "requestType": "anime", "source": "plugin-runtime-fetch-sequence",
                "phase": "provider-runtime-pre-player", "kind": "player-page",
                "sequence": 5, "host": "lplaygo.com", "httpStatus": 200,
                "proofAuthority": False, "publicationAuthority": False,
                "nativePlaybackAuthority": False, "providerJsMutationAllowed": False,
            },
            {
                "client": "tv", "provider": provider, "fixture": "jujutsu-kaisen-s01e01",
                "requestType": "anime", "source": "plugin-runtime-fetch-sequence",
                "phase": "provider-runtime-pre-player", "kind": "hls",
                "sequence": 6, "host": "", "httpStatus": 200,
                "proofAuthority": False, "publicationAuthority": False,
                "nativePlaybackAuthority": False, "providerJsMutationAllowed": False,
            },
        ],
        "prePlayerMediaRootTransitions": ([{
            "client": "tv", "provider": provider, "fixture": "jujutsu-kaisen-s01e01",
            "requestType": "anime", "source": "plugin-runtime-fetch-sequence",
            "kind": "hls", "pattern": "same_media_root_2xx_then_403",
            "phase": "provider-runtime-pre-player",
            "proofAuthority": False, "publicationAuthority": False,
            "nativePlaybackAuthority": False, "providerJsMutationAllowed": False,
            "url": "https://signed.example/master.m3u8?token=SECRET",
        }] if one_shot else []),
        "quickJsDiagnostics": [
            {"client": "tv", "provider": provider, "fixture": "jujutsu-kaisen-s01e01",
             "requestType": "anime", "phase": "call", "category": "none", "count": 0},
            {"client": "tv", "provider": provider, "fixture": "jujutsu-kaisen-s01e01",
             "requestType": "anime", "phase": "result", "category": "none", "count": returned},
            {"client": "tv", "provider": provider, "fixture": "jujutsu-kaisen-s01e01",
             "requestType": "anime", "phase": "error", "category": "reference_error", "count": 0,
             "rawError": "Bearer SECRET_TOKEN and URL https://PRIVATE.example"},
        ],
        "observations": [
            {"client": "tv", "provider": provider, "fixture": "jujutsu-kaisen-s01e01",
             "requestType": "anime", "routeMode": "declared",
             "observationLayer": "extraction", "state": "empty",
             "failureClass": "media_extraction_gap", "returnedCount": 0,
             "url": "https://PRIVATE.example/should-never-leak"},
            {"client": "desktop", "provider": provider, "fixture": "jujutsu-kaisen-s01e01",
             "requestType": "anime", "observationLayer": "player",
             "state": "ready", "failureClass": "healthy",
             "headers": {"Cookie": "SECRET"}},
        ],
    }


with tempfile.TemporaryDirectory() as folder:
    root = Path(folder) / "source"
    (root / "providers").mkdir(parents=True)
    (root / "vf").mkdir()
    (root / "providers/demo.js").write_bytes(b"provider-js-source-a")
    (root / "manifest.json").write_text(json.dumps({"scrapers": [
        {"id": "DEMO", "enabled": True, "filename": "providers/demo.js"},
        {"id": "disabled", "enabled": False, "filename": "providers/demo.js"},
    ]}))
    (root / "vf/manifest.json").write_text('{"scrapers":[]}')
    sha = "a" * 40
    a = mod.merge({}, [report()], source_root=root, source_sha=sha, run_id="1001")
    assert a["authority"] == "official-android-tv-emulator-diagnostic-only"
    assert a["primaryClient"] == "tv"
    assert a["providerCount"] == 1 and a["observationCount"] == 1
    x = a["rows"][0]
    assert x["appSelected"] is True
    assert x["officialClientSha"] == "c" * 40
    assert x["quickJsReturned"] == 0
    assert x["tvPromiseControl"] == "promise_delivery_gap"
    assert x["nativeHardTimeoutObserved"] is True
    assert x["nativeHardTimeoutMs"] == 25000
    assert x["nativeExtractionZeroObserved"] is True
    assert x["nativeExtractionPositiveObserved"] is False
    assert x["sameMediaRootSuccessThenForbidden"] is False
    assert x["hlsPlaylist2xxNearProviderBudgetZeroObserved"] is False
    assert x["nativePrePlayerHostOutcomes"] == [
        {"kind": "player-page", "sequence": 4, "host": "vidzy.live", "httpStatus": 522},
        {"kind": "player-page", "sequence": 5, "host": "lplaygo.com", "httpStatus": 200},
        {"kind": "hls", "sequence": 6, "host": "", "httpStatus": 200},
    ]
    assert x["quickJsErrors"] == ["reference_error"]
    assert x["nativeSourceScriptShapePatterns"] == []
    # Official PluginRuntime is a global logger; only retain whitelisted
    # enums and never turn it into a provider-owned mutation hypothesis.
    runtime = report()
    runtime["runtimeLogUnattributedObservations"] = [
        {"client":"tv","provider":"demo","fixture":"jujutsu-kaisen-s01e01",
         "phase":"fetch_error","category":"dns_error","httpClass":"unknown",
         "failureDomain":"client_runtime_unattributed","providerMutationEligible":False,
         "nativePlaybackAuthority":False,"proofAuthority":False,"publicationAuthority":False,
         "rawUrl":"https://PRIVATE.example/?token=SECRET"},
        {"client":"tv","provider":"demo","fixture":"jujutsu-kaisen-s01e01",
         "phase":"fetch_status","category":"none","httpClass":"4xx",
         "resourceKindHint":"episode_script","responseShapeHint":"html_prefix",
         "failureDomain":"client_runtime_unattributed","providerMutationEligible":False,
         "nativePlaybackAuthority":False,"proofAuthority":False,"publicationAuthority":False},
        {"client":"tv","provider":"demo","fixture":"jujutsu-kaisen-s01e01",
         "phase":"fetch_error","category":"https://PRIVATE.example/SECRET","httpClass":"unknown",
         "failureDomain":"client_runtime_unattributed","providerMutationEligible":True,
         "nativePlaybackAuthority":False,"proofAuthority":False,"publicationAuthority":False},
    ]
    runtime_row = mod.sanitized_rows(runtime)[0]
    assert runtime_row["nativeRuntimeUnattributedPhases"] == ["fetch_error","fetch_status"]
    assert runtime_row["nativeRuntimeUnattributedCategories"] == ["dns_error","none"]
    assert runtime_row["nativeRuntimeUnattributedHttpClasses"] == ["unknown","4xx"]
    assert runtime_row["nativeRuntimeResourceKindHints"] == ["episode_script"]
    assert runtime_row["nativeRuntimeResponseShapeHints"] == ["html_prefix"]
    assert runtime_row["nativeRuntimeResponseHintPairs"] == [{
        "httpClass": "4xx", "resourceKindHint": "episode_script",
        "responseShapeHint": "html_prefix",
    }]
    assert "PRIVATE" not in json.dumps(runtime_row) and "SECRET" not in json.dumps(runtime_row)
    durable_runtime = mod.merge({},[runtime],source_root=root,source_sha=sha,run_id="1009")
    assert durable_runtime["rows"][0]["nativeRuntimeUnattributedCategories"] == ["dns_error","none"]
    assert all(v is False for k,v in durable_runtime.items()
               if k in {"proofAuthority","nativePlaybackAuthority","providerMutationAuthority","publicationAuthority"})
    assert "SECRET" not in json.dumps(durable_runtime)
    assert durable_runtime["rows"][0]["nativeRuntimeResponseHintPairs"] == [{
        "httpClass": "4xx", "resourceKindHint": "episode_script",
        "responseShapeHint": "html_prefix",
    }]
    # Same-request classification stays bound; never derive an HTML 2xx
    # script from separate 2xx JSON and 4xx HTML events.
    paired = report()
    observed = runtime["runtimeLogUnattributedObservations"][1]
    paired["runtimeLogUnattributedObservations"] = [
        {**observed, "httpClass": "2xx",
         "resourceKindHint": "search_path_hint",
         "responseShapeHint": "json_object_prefix"},
        {**observed, "httpClass": "4xx",
         "resourceKindHint": "episode_script",
         "responseShapeHint": "html_prefix"},
        {**observed, "httpClass": "2xx",
         "resourceKindHint": "https://PRIVATE.example/?token=SECRET",
         "responseShapeHint": "html_prefix"},
        {**observed, "httpClass": "2xx",
         "resourceKindHint": "episode_script",
         "responseShapeHint": "PRIVATE"},
        {**observed, "httpClass": "2xx",
         "resourceKindHint": "search_path_hint",
         "responseShapeHint": "json_object_prefix"},
    ]
    clean = mod.sanitized_rows(paired)[0]
    assert clean["nativeRuntimeResponseHintPairs"] == [
        {"httpClass": "2xx", "resourceKindHint": "search_path_hint",
         "responseShapeHint": "json_object_prefix"},
        {"httpClass": "4xx", "resourceKindHint": "episode_script",
         "responseShapeHint": "html_prefix"},
    ], clean["nativeRuntimeResponseHintPairs"]
    assert "PRIVATE" not in json.dumps(clean)
    carried = mod.merge({}, [paired], source_root=root, source_sha=sha, run_id="1033")
    assert carried["rows"][0]["nativeRuntimeResponseHintPairs"] == clean["nativeRuntimeResponseHintPairs"]
    assert mod.merge(carried, [], source_root=root, source_sha=sha,
                     run_id="1034")["rows"][0]["nativeRuntimeResponseHintPairs"] == clean["nativeRuntimeResponseHintPairs"]
    assert "PRIVATE" not in json.dumps(carried)
    script_shape = report()
    script_shape["sourceScriptShapeDiagnostics"] = [
        {
            "client": "tv", "provider": "demo", "fixture": "jujutsu-kaisen-s01e01",
            "requestType": "anime", "phase": "provider-runtime-pre-player",
            "expectedResource": "javascript_episode_source",
            "pattern": "script_html_2xx", "httpStatusClass": "2xx",
            "proofAuthority": False, "publicationAuthority": False,
            "nativePlaybackAuthority": False, "providerJsMutationAllowed": False,
            "coreOrManifestProposalAllowed": False,
            "url": "https://PRIVATE.example/episodes.js?token=SECRET",
            "rawHtml": "PRIVATE",
        },
        {
            "client": "tv", "provider": "demo", "fixture": "jujutsu-kaisen-s01e01",
            "requestType": "anime", "phase": "provider-runtime-pre-player",
            "expectedResource": "javascript_episode_source",
            "pattern": "script_http_missing", "httpStatusClass": "4xx",
            "proofAuthority": False, "publicationAuthority": False,
            "nativePlaybackAuthority": False, "providerJsMutationAllowed": False,
            "coreOrManifestProposalAllowed": False,
        },
        {
            "client": "tv", "provider": "demo", "fixture": "jujutsu-kaisen-s01e01",
            "requestType": "anime", "phase": "provider-runtime-pre-player",
            "expectedResource": "javascript_episode_source",
            "pattern": "script_html_2xx", "httpStatusClass": "4xx",
            "proofAuthority": False, "publicationAuthority": False,
            "nativePlaybackAuthority": False, "providerJsMutationAllowed": False,
            "coreOrManifestProposalAllowed": False,
        },
    ]
    shape_row = mod.sanitized_rows(script_shape)[0]
    assert shape_row["nativeSourceScriptShapePatterns"] == ["script_html_2xx", "script_http_missing"]
    assert "PRIVATE" not in json.dumps(shape_row)
    persisted_shape = mod.merge({}, [script_shape], source_root=root, source_sha=sha, run_id="1011")
    assert persisted_shape["rows"][0]["nativeSourceScriptShapePatterns"] == ["script_html_2xx", "script_http_missing"]
    assert mod.merge(persisted_shape, [], source_root=root, source_sha=sha, run_id="1012")["rows"][0][
        "nativeSourceScriptShapePatterns"
    ] == ["script_html_2xx", "script_http_missing"]
    script_shape["sourceScriptShapeDiagnostics"][0]["providerJsMutationAllowed"] = True
    assert mod.sanitized_rows(script_shape)[0]["nativeSourceScriptShapePatterns"] == ["script_http_missing"]
    script_shape["appSelectionObservations"][0]["eligible"] = False
    assert mod.sanitized_rows(script_shape)[0]["nativeSourceScriptShapePatterns"] == []

    # Whole-catalogue family evidence must reach Learning instead of being
    # silently truncated after the first 32 selected providers.
    cohort_root = Path(folder) / "cohort-source"
    (cohort_root / "providers").mkdir(parents=True)
    (cohort_root / "vf").mkdir()
    cohort_names = [f"cohort{i:02d}" for i in range(60)]
    for name in cohort_names:
        (cohort_root / "providers" / f"{name}.js").write_text(f"// {name} test fixture")
    (cohort_root / "manifest.json").write_text(json.dumps({"scrapers": [
        {"id": name, "enabled": True, "filename": f"providers/{name}.js"}
        for name in cohort_names
    ]}))
    (cohort_root / "vf/manifest.json").write_text('{"scrapers":[]}')
    cohort_report = {
        "schemaVersion": 5, "evidenceComplete": True, "officialClientSha": "d" * 40,
        "appSelectionObservations": [
            {"client": "tv", "provider": name, "fixture": "jujutsu-kaisen-s01e01",
             "requestType": "anime", "eligible": True}
            for name in cohort_names
        ],
        "sourceScriptShapeDiagnostics": [
            {"client": "tv", "provider": name, "fixture": "jujutsu-kaisen-s01e01",
             "requestType": "anime", "phase": "provider-runtime-pre-player",
             "expectedResource": "javascript_episode_source",
             "pattern": "script_html_2xx", "httpStatusClass": "2xx",
             "proofAuthority": False, "publicationAuthority": False,
             "nativePlaybackAuthority": False, "providerJsMutationAllowed": False,
             "coreOrManifestProposalAllowed": False, "rawHtml": "SECRET_HTML"}
            for name in cohort_names
        ],
    }
    assert len(mod.sanitized_rows(cohort_report)) == 60
    cohort_memory = mod.merge({}, [cohort_report], source_root=cohort_root,
                              source_sha=sha, run_id="1013")
    assert cohort_memory["providerCount"] == 60
    assert cohort_memory["observationCount"] == 60
    assert {row["provider"] for row in cohort_memory["rows"]} == set(cohort_names)
    assert all(row["nativeSourceScriptShapePatterns"] == ["script_html_2xx"]
               and row["appSelected"] is True
               and row["providerMutationAuthority"] is False
               and row["publicationAuthority"] is False
               for row in cohort_memory["rows"])
    assert "SECRET_HTML" not in json.dumps(cohort_memory)

    assert x["quickJsPhases"] == ["call", "result", "error"]
    assert x["playerStates"] == []
    assert x["readerEvidenceComplete"] is False
    assert len(x["providerArtifactSha256"]) == 64
    for flag in ("proofAuthority", "publicationAuthority",
                 "nativePlaybackAuthority", "providerMutationAuthority"):
        assert x[flag] is False
        assert a[flag] is False
    wire = json.dumps(a)
    for forbidden in ("PRIVATE", "Bearer", "SECRET", "Cookie", "https://", "rawError", "embed?"):
        assert forbidden not in wire, forbidden

    one_shot = mod.sanitized_rows(report(one_shot=True))[0]
    assert one_shot["sameMediaRootSuccessThenForbidden"] is True
    one_shot_wire = json.dumps(one_shot)
    for forbidden in ("signed.example", "SECRET", "token=", "https://"):
        assert forbidden not in one_shot_wire
    forged_one_shot = report(one_shot=True)
    forged_one_shot["prePlayerMediaRootTransitions"][0]["providerJsMutationAllowed"] = True
    assert mod.sanitized_rows(forged_one_shot)[0]["sameMediaRootSuccessThenForbidden"] is False

    budget_hls = report()
    budget_hls["prePlayerMediaRootTransitions"] = [{
        "client": "tv", "provider": "demo", "fixture": "jujutsu-kaisen-s01e01",
        "requestType": "anime", "source": "plugin-runtime-fetch-sequence",
        "kind": "hls", "pattern": "hls_playlist_2xx_near_25s_zero_preplayer",
        "phase": "provider-runtime-pre-player",
        "proofAuthority": False, "publicationAuthority": False,
        "nativePlaybackAuthority": False, "providerJsMutationAllowed": False,
        "url": "https://signed.example/?token=SECRET",
    }]
    budget_row = mod.sanitized_rows(budget_hls)[0]
    assert budget_row["hlsPlaylist2xxNearProviderBudgetZeroObserved"] is True
    assert budget_row["sameMediaRootSuccessThenForbidden"] is False
    for secret in ("signed.example", "SECRET", "token=", "https://"):
        assert secret not in json.dumps(budget_row)
    forged_budget = report()
    forged_budget["prePlayerMediaRootTransitions"] = [
        {**budget_hls["prePlayerMediaRootTransitions"][0],
         "providerJsMutationAllowed": True}]
    assert mod.sanitized_rows(forged_budget)[0]["hlsPlaylist2xxNearProviderBudgetZeroObserved"] is False
    invalid_budget = report()
    invalid_budget["prePlayerMediaRootTransitions"] = [
        {**budget_hls["prePlayerMediaRootTransitions"][0],
         "phase": "production-player"}]
    assert mod.sanitized_rows(invalid_budget)[0]["hlsPlaylist2xxNearProviderBudgetZeroObserved"] is False

    assert mod.merge(a, [report()], source_root=root,
                     source_sha=sha, run_id="1001")["observationCount"] == 1
    (root / "providers/demo.js").write_bytes(b"provider-js-source-b")
    b = mod.merge(a, [report(returned=2, complete=True)],
                  source_root=root, source_sha="b"*40, run_id="1002")
    assert b["observationCount"] == 2
    assert b["rows"][0]["quickJsReturned"] == 2
    assert b["rows"][0]["nativeExtractionZeroObserved"] is True  # independent native result, no media proof
    assert b["rows"][0]["readerEvidenceComplete"] is True
    assert b["rows"][0]["providerArtifactSha256"] != b["rows"][1]["providerArtifactSha256"]
    assert b["rows"][0]["nativePlaybackAuthority"] is False
    assert b["rows"][1]["tvPromiseControl"] == "promise_delivery_gap"
    assert b["rows"][1]["nativeHardTimeoutObserved"] is True
    assert b["rows"][1]["nativeHardTimeoutMs"] == 25000
    assert b["rows"][0]["officialClientSha"] == "c" * 40
    assert b["rows"][1]["officialClientSha"] == "c" * 40
    versioned = report(returned=2, complete=True)
    versioned["officialClientSha"] = "d" * 40
    newer = mod.merge(b, [versioned], source_root=root, source_sha="b"*40, run_id="1004")
    assert newer["rows"][0]["officialClientSha"] == "d" * 40
    assert newer["rows"][1]["officialClientSha"] == "c" * 40
    forged = report()
    forged["officialClientSha"] = "https://SECRET.example/fake"
    assert mod.sanitized_rows(forged)[0]["officialClientSha"] == ""
    unknown = report()
    del unknown["officialClientSha"]
    assert mod.sanitized_rows(unknown)[0]["officialClientSha"] == ""
    for i in range(1003, 1035):
        b = mod.merge(b, [report()], source_root=root, source_sha="b"*40, run_id=str(i))
    assert b["observationCount"] == 10
    assert b["providerCount"] == 1

    disabled_report = report("disabled")
    # Never learn from a disabled provider as an executable test.
    assert mod.merge({}, [disabled_report], source_root=root,
                     source_sha=sha, run_id="1005")["observationCount"] == 0
    for invalid in ("", "short", "x" * 40):
        try:
            mod.merge({}, [report()], source_root=root, source_sha=invalid, run_id="2000")
        except ValueError:
            pass
        else:
            raise AssertionError("invalid source SHA accepted")

    # A faked successful desktop event cannot pass as a TV player result.
    spoof = report()
    spoof["quickJsDiagnostics"] = []
    spoof["appSelectionObservations"] = []
    # Even a forged native extraction record without app selection and
    # QuickJS markers must never enter the Brain at all.
    assert mod.sanitized_rows(spoof) == []
    forged_execution = report()
    forged_execution["nativeExecutionDiagnostics"][0]["publicationAuthority"] = True
    assert mod.sanitized_rows(forged_execution)[0]["nativeHardTimeoutObserved"] is False
    forged_execution = report()
    forged_execution["nativeExecutionDiagnostics"][0]["failureClass"] = "https://private.example/t"
    assert mod.sanitized_rows(forged_execution)[0]["nativeHardTimeoutObserved"] is False
    forged_control = report()
    forged_control["quickJsPromiseControls"][0]["publicationAuthority"] = True
    assert mod.sanitized_rows(forged_control)[0]["tvPromiseControl"] == "not_observed"
    forged_control = report()
    forged_control["quickJsPromiseControls"][0]["status"] = "https://private.example/t"
    assert mod.sanitized_rows(forged_control)[0]["tvPromiseControl"] == "not_observed"
    invisible_control = report(selected=False)
    assert mod.sanitized_rows(invisible_control)[0]["tvPromiseControl"] == "not_observed"
    assert mod.sanitized_rows(invisible_control)[0]["nativeHardTimeoutObserved"] is False

    malicious = report()
    malicious["quickJsDiagnostics"][2]["category"] = "https://PRIVATE.example"
    assert mod.sanitized_rows(malicious)[0]["quickJsErrors"] == []

# Exact source-pinned TV: two results, HLS probe HTTP 403 and player READY
# without video format. Separate transport-probe hypothesis from native decode.
tv_terminal = report(returned=0, complete=True)
tv_terminal["extractionHealthyObservations"] = [
    {"client": "tv", "provider": "demo", "fixture": "jujutsu-kaisen-s01e01",
     "requestType": "anime", "routeMode": "declared",
     "observationLayer": "extraction", "state": "non_empty",
     "failureClass": "healthy", "returnedCount": 2,
     "url": "https://PRIVATE.example/?secret=TOKEN"},
]
tv_terminal["observations"] = [
    {"client": "tv", "provider": "demo", "fixture": "jujutsu-kaisen-s01e01",
     "requestType": "anime", "routeMode": "declared",
     "observationLayer": "player", "state": "ready",
     "failureClass": "healthy", "playerVideoFormatObserved": False,
     "playerAudioTrackCount": 0, "url": "https://PRIVATE.example/?secret=TOKEN"},
]
tv_terminal["terminalTransportDiagnostics"] = [{
    "client": "tv", "provider": "demo", "fixture": "jujutsu-kaisen-s01e01",
    "requestType": "anime", "index": 0,
    "source": "independent-terminal-transport-probe",
    "state": "dead", "kind": "hls", "httpStatus": 403,
    "proofAuthority": False, "publicationAuthority": False,
    "nativePlaybackAuthority": False, "providerJsMutationAllowed": False,
    "url": "https://PRIVATE.example/?secret=TOKEN",
    "headers": {"Cookie": "PRIVATE"},
}]
tv_row = mod.sanitized_rows(tv_terminal)[0]
assert tv_row["nativeExtractionPositiveObserved"] is True
assert tv_row["nativeExtractionReturnedCount"] == 2
assert tv_terminal["quickJsDiagnostics"][0]["phase"] == "call"
assert tv_terminal["extractionHealthyObservations"][0]["returnedCount"] == 2
assert tv_row["quickJsReturned"] == 0  # no QuickJS console result is not empty extraction
assert tv_row["playerVideoFormatUnverified"] is True
classified = json.loads(json.dumps(tv_terminal))
classified["observations"][0]["failureClass"] = "playback_video_format_unverified"
classified_row = mod.sanitized_rows(classified)[0]
assert "playback_video_format_unverified" in classified_row["playerFailureClasses"]
assert classified_row["playerVideoFormatUnverified"] is True
assert classified_row["providerMutationAuthority"] is False
assert "PRIVATE" not in json.dumps(classified_row)
for typed_failure in (
    "playback_http_access", "playback_decoder",
    # Official Purstream/Oppenheimer is READY with 2 audio tracks and 3
    # supported Media3 subtitle formats, but the TV subtitle UI returns -1.
    # Preserve the typed BLOCKING defect; never convert it into healthy.
    "playback_subtitle_tracks_unverified", "playback_subtitle_languages_unverified",
    "playback_audio_tracks_unverified", "playback_audio_languages_unverified",
    "playback_subtitle_ui_observer_empty", "playback_audio_ui_observer_empty",
):
    classified["observations"][0]["failureClass"] = typed_failure
    typed_row = mod.sanitized_rows(classified)[0]
    assert typed_failure in typed_row["playerFailureClasses"]
    # Evidence completeness is attested by the input envelope, never
    # manufactured from a typed reader-failure label.
    assert typed_row["readerEvidenceComplete"] is tv_terminal["evidenceComplete"]
    assert typed_row["nativePlaybackAuthority"] is False
    assert typed_row["providerMutationAuthority"] is False
classified["observations"][0]["failureClass"] = "https://private.example/secret"
assert mod.sanitized_rows(classified)[0]["playerFailureClasses"] == []

assert tv_row["independentTerminalHttpStatuses"] == [403]
assert tv_row["nativePlaybackAuthority"] is False
assert "PRIVATE" not in json.dumps(tv_row)
faked = json.loads(json.dumps(tv_terminal))
faked["terminalTransportDiagnostics"][0]["providerJsMutationAllowed"] = True
assert mod.sanitized_rows(faked)[0]["independentTerminalHttpStatuses"] == []
faked = json.loads(json.dumps(tv_terminal))
faked["terminalTransportDiagnostics"][0]["httpStatus"] = 200
assert mod.sanitized_rows(faked)[0]["independentTerminalHttpStatuses"] == []
faked = json.loads(json.dumps(tv_terminal))
faked["observations"][0]["playerVideoFormatObserved"] = True
assert mod.sanitized_rows(faked)[0]["playerVideoFormatUnverified"] is False
faked = report(selected=False)
faked["terminalTransportDiagnostics"] = tv_terminal["terminalTransportDiagnostics"]
assert mod.sanitized_rows(faked)[0]["independentTerminalHttpStatuses"] == []

native_workflow = (ROOT / ".github/workflows/native-corpus-device-targeted.yml").read_text()
feedback_workflow = (ROOT / ".github/workflows/brain-android-tv-emulator-feedback.yml").read_text()
assert "Diagnose sanitized targeted native evidence for Brain" in native_workflow
assert "native-corpus-tv-*" in feedback_workflow
assert "github.event.workflow_run.head_repository.full_name == github.repository" in feedback_workflow
assert "github.event.workflow_run.head_branch == 'main'" in feedback_workflow
assert "tested-source" in feedback_workflow
assert "ingest_brain_android_tv_emulator.py" in feedback_workflow
assert "automation/brain-android-tv-emulator-history.json" in feedback_workflow
assert "route_android_tv_emulator_feedback.py" in feedback_workflow
assert "--source-sha \"$NATIVE_SOURCE_SHA\"" in feedback_workflow
assert "--run-id \"$NATIVE_RUN_ID\"" in feedback_workflow
assert "brain-tv-route-" in feedback_workflow
assert "persist-credentials: false" in feedback_workflow



# Official READY is not proof of correct media. The content-proof frontier must
# persist across real native feedback sessions as bounded, nonpromoting Brain
# evidence, including strict cross-work image attribution.
proof = report(complete=True)
proof["extractionHealthyObservations"] = [{
    "client": "tv", "provider": "demo", "fixture": "jujutsu-kaisen-s01e01",
    "requestType": "anime", "routeMode": "declared",
    "observationLayer": "extraction", "state": "non_empty",
    "failureClass": "healthy", "returnedCount": 1,
}]
proof["observations"] = [{
    "client": "tv", "provider": "demo", "fixture": "jujutsu-kaisen-s01e01",
    "requestType": "anime", "routeMode": "declared",
    "observationLayer": "player", "state": "ready", "failureClass": "healthy",
}]
debt = {
    "client": "tv", "provider": "demo", "fixture": "jujutsu-kaisen-s01e01",
    "kind": "missing_media_identity_or_transport_proof",
    "blockedStage": "stream_identity_unverified",
    "contextRelation": "not_run",
    "nextEvidenceTool": "source_episode_identity_coordinate",
    "causalHypothesisStatus": "unproven", "providerJsMutationAllowed": False,
    "proofAuthority": False, "nativePlaybackAuthority": False,
    "publicationAuthority": False, "rawAddressRetained": False,
    "url": "https://PRIVATE.example/?secret=TOKEN",
}
proof["nativeProofDebtTasks"] = [debt]
row = mod.sanitized_rows(proof)[0]
assert row["nativeExtractionPositiveObserved"] is True
assert len(row["nativeProofDebtTasks"]) == 1, row
assert row["nativeProofDebtTasks"][0]["nextEvidenceTool"] == "source_episode_identity_coordinate"
assert "PRIVATE" not in json.dumps(row)
# An explicitly timed-out official reader must be a nonpromoting evidence
# task even if the source-side title/episode is also still unverified.
timed_out_debt = {**debt, "blockedStage": "official_player_timeout",
                  "nextEvidenceTool": "official_player_timeout_trace"}
assert mod.sanitize_native_proof_debt(timed_out_debt)["nextEvidenceTool"] == "official_player_timeout_trace"
assert mod.sanitize_native_proof_debt({**timed_out_debt,
    "proofAuthority": True}) is None
assert row["providerMutationAuthority"] is False
assert row["proofAuthority"] is False

# Bad authority, unknown tools and malformed scopes must not survive.
spoof = json.loads(json.dumps(proof))
spoof["nativeProofDebtTasks"][0]["proofAuthority"] = True
assert mod.sanitized_rows(spoof)[0]["nativeProofDebtTasks"] == []
spoof = json.loads(json.dumps(proof))
spoof["nativeProofDebtTasks"][0]["nextEvidenceTool"] = "https://PRIVATE.example/?token=SECRET"
assert mod.sanitized_rows(spoof)[0]["nativeProofDebtTasks"] == []
spoof = json.loads(json.dumps(proof))
spoof["nativeProofDebtTasks"][0]["fixture"] = "other-episode"
assert mod.sanitized_rows(spoof)[0]["nativeProofDebtTasks"] == []
spoof = json.loads(json.dumps(proof))
spoof["nativeProofDebtTasks"][0]["provider"] = "other-provider"
assert mod.sanitized_rows(spoof)[0]["nativeProofDebtTasks"] == []
spoof = json.loads(json.dumps(proof))
spoof["evidenceComplete"] = False
assert mod.sanitized_rows(spoof)[0]["nativeProofDebtTasks"] == []

# Incomplete reader gate + exact official negative join: retain diagnosis
# without claiming that the media or the provider is functional.
partial_movie = json.loads(json.dumps(proof))
partial_movie["evidenceComplete"] = False
for collection in ("appSelectionObservations", "extractionHealthyObservations", "observations"):
    for observation in partial_movie[collection]:
        observation["fixture"] = "interstellar-2014"
        observation["requestType"] = "movie"
partial_movie["nativeProofDebtTasks"] = [{
    **debt, "fixture": "interstellar-2014",
    "nextEvidenceTool": "provider_owned_movie_title_and_runtime",
    "temporalState": "transition_into_visible_scene_unverified",
}]
strict_movie_join = {
    "client": "tv", "provider": "demo", "fixture": "interstellar-2014",
    "requestType": "movie", "sourceLogIndex": 0,
    "complete": False, "blockingStage": "stream_identity_unverified",
    "diagnosticOnly": True, "publicationAuthority": False,
    "providerJsMutationAllowed": False, "rawAddressRetained": False,
}
partial_movie["nativeIdentityJoinDiagnostics"] = [strict_movie_join]
partial = mod.sanitized_rows(partial_movie)
assert len(partial) == 1
assert partial[0]["readerEvidenceComplete"] is False
assert partial[0]["nativeExtractionPositiveObserved"] is True
assert len(partial[0]["nativeProofDebtTasks"]) == 1
assert partial[0]["nativeProofDebtTasks"][0]["nextEvidenceTool"] == "provider_owned_movie_title_and_runtime"
assert all(partial[0][field] is False for field in (
    "proofAuthority", "publicationAuthority", "nativePlaybackAuthority",
    "providerMutationAuthority",
))
for defect in (
    {"complete": True}, {"requestType": "anime"},
    {"blockingStage": "official_player_timeout"}, {"fixture": "different-movie"},
    {"diagnosticOnly": False}, {"publicationAuthority": True},
    {"providerJsMutationAllowed": True}, {"rawAddressRetained": True},
    {"sourceLogIndex": True}, {"sourceLogIndex": -1},
):
    bad = json.loads(json.dumps(partial_movie))
    bad["nativeIdentityJoinDiagnostics"][0].update(defect)
    assert mod.sanitized_rows(bad)[0]["nativeProofDebtTasks"] == [], defect
bad = json.loads(json.dumps(partial_movie))
bad["nativeIdentityJoinDiagnostics"].append({**strict_movie_join, "sourceLogIndex": 1})
assert mod.sanitized_rows(bad)[0]["nativeProofDebtTasks"] == []
bad = json.loads(json.dumps(partial_movie))
bad["nativeIdentityJoinDiagnostics"] = []
assert mod.sanitized_rows(bad)[0]["nativeProofDebtTasks"] == []
bad = json.loads(json.dumps(partial_movie))
bad["nativeProofDebtTasks"][0]["kind"] = "suspected_cross_work_visual_reuse"
bad["nativeProofDebtTasks"][0]["nextEvidenceTool"] = "cross_work_segment_and_frame_identity"
bad["nativeProofDebtTasks"][0]["contextRelation"] = "not_applicable"
bad["nativeProofDebtTasks"][0]["fixtureB"] = "second-movie"
assert mod.sanitized_rows(bad)[0]["nativeProofDebtTasks"] == []
spoof = json.loads(json.dumps(proof))
spoof["appSelectionObservations"][0]["eligible"] = False
assert mod.sanitized_rows(spoof)[0]["nativeProofDebtTasks"] == []
spoof = json.loads(json.dumps(proof))
spoof["extractionHealthyObservations"] = []
assert mod.sanitized_rows(spoof)[0]["nativeProofDebtTasks"] == []
spoof = json.loads(json.dumps(proof))
spoof["appSelectionObservations"].append({
    "client": "tv", "provider": "demo", "fixture": "jujutsu-kaisen-s01e01",
    "requestType": "tv", "eligible": True,
})
spoof["observations"].append({
    "client": "tv", "provider": "demo", "fixture": "jujutsu-kaisen-s01e01",
    "requestType": "tv", "observationLayer": "extraction", "routeMode": "declared",
    "state": "empty", "failureClass": "media_extraction_gap", "returnedCount": 0,
})
assert all(not r["nativeProofDebtTasks"] for r in mod.sanitized_rows(spoof))

# Temporal visual observation is *not* decoding or title proof. It can
# prioritize the native decoder evidence task, but cannot allow JS mutations,
# trusted media identity, or a resurrected historical positive match.
temporal_proof = json.loads(json.dumps(proof))
temporal_proof["nativeProofDebtTasks"] = [{
    **debt, "temporalState": "static_or_low_change",
    "nextEvidenceTool": "official_player_terminal_frame_probe",
}]
temporal_selected = mod.sanitized_rows(temporal_proof)[0]["nativeProofDebtTasks"]
assert len(temporal_selected) == 1, temporal_selected
assert temporal_selected[0]["temporalState"] == "static_or_low_change"
assert temporal_selected[0]["nextEvidenceTool"] == "official_player_terminal_frame_probe"
assert temporal_selected[0]["providerJsMutationAllowed"] is False
assert temporal_selected[0]["publicationAuthority"] is False
for change in (
    {"temporalState": "verified_decoded_media"},
    {"temporalState": "https://PRIVATE.example/?secret=TOKEN"},
    {"temporalState": "static_or_low_change",
     "nextEvidenceTool": "node_url_rotation_vs_native_final_media"},
    {"proofAuthority": True},
    {"publicationAuthority": True},
):
    tampered = json.loads(json.dumps(temporal_proof))
    tampered["nativeProofDebtTasks"][0].update(change)
    assert mod.sanitized_rows(tampered)[0]["nativeProofDebtTasks"] == [], change

# Real official TV cross-source visual receipts must survive Brain -> Python
# sanitation -> durable learning memory. A bare/forged debt marker cannot
# fabricate video movement, source identity, or provider repair authority.
cross_proof = json.loads(json.dumps(proof))
cross_proof["nativeProofDebtTasks"] = [{
    **debt,
    "temporalState": "transition_into_visible_scene_unverified",
    "crossCaptureVisualState": "cross_capture_visible_change_candidate",
}]
cross_receipt = {
    "client": "tv", "provider": "demo", "fixture": "jujutsu-kaisen-s01e01",
    "state": "cross_capture_visible_change_candidate",
    "changedFraction": .9236, "meanDelta": 83.74,
    "diagnosticOnly": True, "proofAuthority": False,
    "nativePlaybackAuthority": False, "contentIdentityAuthority": False,
    "publicationAuthority": False, "providerJsMutationAllowed": False,
    "rawAddressRetained": False,
}
cross_proof["nativeVisualCrossCaptureDiagnostics"] = [cross_receipt]
cross_row = mod.sanitized_rows(cross_proof)[0]["nativeProofDebtTasks"]
assert len(cross_row) == 1, cross_row
assert cross_row[0]["crossCaptureVisualState"] == "cross_capture_visible_change_candidate"
assert cross_row[0]["nextEvidenceTool"] == "source_episode_identity_coordinate"
assert cross_row[0]["proofAuthority"] is False
assert cross_row[0]["providerJsMutationAllowed"] is False

for injected in (
    {"crossCaptureVisualState": "verified_decoded_media"},
    {"crossCaptureVisualState": "https://PRIVATE.example/?secret=TOKEN"},
    {"crossCaptureVisualState": True},
):
    spoofed = json.loads(json.dumps(cross_proof))
    spoofed["nativeProofDebtTasks"][0].update(injected)
    assert mod.sanitized_rows(spoofed)[0]["nativeProofDebtTasks"] == [], injected
for invalid_receipt in (
    None,
    {**cross_receipt, "proofAuthority": True},
    {**cross_receipt, "contentIdentityAuthority": True},
    {**cross_receipt, "provider": "other-provider"},
    {**cross_receipt, "fixture": "other-episode"},
    {**cross_receipt, "changedFraction": True},
    {**cross_receipt, "state": "verified_decoded_media"},
):
    spoofed = json.loads(json.dumps(cross_proof))
    spoofed["nativeVisualCrossCaptureDiagnostics"] = (
        [] if invalid_receipt is None else [invalid_receipt]
    )
    tasks = mod.sanitized_rows(spoofed)[0]["nativeProofDebtTasks"]
    assert len(tasks) == 1 and tasks[0]["crossCaptureVisualState"] == "not_observed", invalid_receipt
    assert tasks[0]["nextEvidenceTool"] == "source_episode_identity_coordinate"
for extra in ({**cross_receipt, "meanDelta": 80},):
    spoofed = json.loads(json.dumps(cross_proof))
    spoofed["nativeVisualCrossCaptureDiagnostics"].append(extra)
    tasks = mod.sanitized_rows(spoofed)[0]["nativeProofDebtTasks"]
    assert len(tasks) == 1 and tasks[0]["crossCaptureVisualState"] == "not_observed"

# A visible screenshot after zero native streams must never establish
# cross-work visual reuse or be attached to a different provider/fixture.
visual = json.loads(json.dumps(proof))
peer = "boruto-naruto-next-generations-2017-s01e01"
visual["appSelectionObservations"].append({
    "client": "tv", "provider": "demo", "fixture": peer,
    "requestType": "anime", "eligible": True,
})
visual["extractionHealthyObservations"].append({
    "client": "tv", "provider": "demo", "fixture": peer,
    "requestType": "anime", "routeMode": "declared",
    "observationLayer": "extraction", "state": "non_empty",
    "failureClass": "healthy", "returnedCount": 1,
})
visual["observations"].append({
    "client": "tv", "provider": "demo", "fixture": peer,
    "requestType": "anime", "routeMode": "declared",
    "observationLayer": "player", "state": "ready", "failureClass": "healthy",
})
visual["nativeProofDebtTasks"].append({
    **debt, "kind": "suspected_cross_work_visual_reuse",
    "fixtureB": peer, "blockedStage": "stream_identity_unverified",
    "contextRelation": "not_applicable",
    "nextEvidenceTool": "cross_work_segment_and_frame_identity",
})
visual_rows = mod.sanitized_rows(visual)
owned = next(r for r in visual_rows if r["fixture"] == "jujutsu-kaisen-s01e01")
assert len(owned["nativeProofDebtTasks"]) == 2, owned
visual_debt = next(r for r in owned["nativeProofDebtTasks"]
                   if r["kind"] == "suspected_cross_work_visual_reuse")
assert visual_debt["peerFixture"] == peer
assert visual_debt["providerJsMutationAllowed"] is False
assert "PRIVATE" not in json.dumps(visual_rows)
missing_peer = json.loads(json.dumps(visual))
missing_peer["extractionHealthyObservations"].pop()
assert len(mod.sanitized_rows(missing_peer)[0]["nativeProofDebtTasks"]) == 1
missing_peer = json.loads(json.dumps(visual))
missing_peer["observations"].pop()
assert len(mod.sanitized_rows(missing_peer)[0]["nativeProofDebtTasks"]) == 1

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    (root / "providers").mkdir()
    (root / "vf").mkdir()
    (root / "providers/demo.js").write_bytes(b"test-provider-public-byte-source")
    (root / "manifest.json").write_text(json.dumps({"scrapers": [
        {"id": "demo", "enabled": True, "filename": "providers/demo.js"},
    ]}))
    (root / "vf/manifest.json").write_text('{"scrapers":[]}')
    source_sha = "b" * 40
    durable = mod.merge({}, [visual], source_root=root, source_sha=source_sha,
                        run_id="48079287382")
    stored = next(r for r in durable["rows"] if r["fixture"] == "jujutsu-kaisen-s01e01")
    assert len(stored["nativeProofDebtTasks"]) == 2, stored
    assert "PRIVATE" not in json.dumps(durable)
    assert durable["providerMutationAuthority"] is False
    temporal_ledger = mod.merge({}, [temporal_proof], source_root=root,
                                source_sha=source_sha, run_id="48079287382")
    stored_temporal = temporal_ledger["rows"][0]["nativeProofDebtTasks"][0]
    assert stored_temporal["temporalState"] == "static_or_low_change"
    assert stored_temporal["nextEvidenceTool"] == "official_player_terminal_frame_probe"
    assert stored_temporal["providerJsMutationAllowed"] is False
    cross_ledger = mod.merge({}, [cross_proof], source_root=root,
                             source_sha=source_sha, run_id="48079287382")
    stored_cross = cross_ledger["rows"][0]["nativeProofDebtTasks"][0]
    assert stored_cross["crossCaptureVisualState"] == "cross_capture_visible_change_candidate"
    assert stored_cross["nextEvidenceTool"] == "source_episode_identity_coordinate"
    assert stored_cross["providerJsMutationAllowed"] is False
    assert stored_cross["nativePlaybackAuthority"] is False
    assert stored_cross["publicationAuthority"] is False
    cross_next = mod.merge(cross_ledger, [], source_root=root,
                           source_sha=source_sha, run_id="48079287383")
    assert cross_next["rows"][0]["nativeProofDebtTasks"][0] == stored_cross
    assert "PRIVATE" not in json.dumps(cross_next)
    temporal_next = mod.merge(temporal_ledger, [], source_root=root,
                              source_sha=source_sha, run_id="48079287383")
    assert temporal_next["rows"][0]["nativeProofDebtTasks"][0] == stored_temporal
    next_run = mod.merge(durable, [], source_root=root, source_sha=source_sha,
                         run_id="48079287383")
    survived = next(r for r in next_run["rows"]
                    if r["fixture"] == "jujutsu-kaisen-s01e01")
    assert len(survived["nativeProofDebtTasks"]) == 2, survived
    assert next(t for t in survived["nativeProofDebtTasks"]
                if t["kind"] == "suspected_cross_work_visual_reuse")["peerFixture"] == peer
    assert "PRIVATE" not in json.dumps(next_run)

print("NATIVE_PROOF_DEBT_PERSISTENCE_OK source_pinned=true fixtures=2 obligations=2 publication=false")


# The official app did NOT execute in an Android TV Gradle 429 failure.
# Keep that separate from the "appSelected" / provider runtime evidence
# and preserve the source-pinned diagnostic between Brain Learning waves.
gradle_block = {
    "client": "tv", "provider": "demo", "fixture": "jujutsu-kaisen-s01e01",
    "phase": "gradle_dependency_resolution", "cause": "gradle_dependency_http_429",
    "providerExecuted": False, "diagnosticOnly": True,
    "providerJsMutationAllowed": False, "proofAuthority": False,
    "publicationAuthority": False, "nativePlaybackAuthority": False,
    "rawAddressRetained": False,
    "rawGradleException": "https://repo.maven.apache.org/?token=PRIVATE",
}
gradle_report = {
    "schemaVersion": 5, "evidenceComplete": False, "officialClientSha": "c" * 40,
    "nativeBuildEnvironmentBlockDiagnostics": [gradle_block],
}
with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    (root / "providers").mkdir()
    (root / "vf").mkdir()
    (root / "providers/demo.js").write_bytes(b"fixture byte identity; not executed")
    (root / "manifest.json").write_text(json.dumps({"scrapers": [
        {"id": "demo", "enabled": True, "filename": "providers/demo.js"}
    ]}))
    (root / "vf/manifest.json").write_text('{"scrapers":[]}')
    result = mod.merge({}, [gradle_report], source_root=root,
                       source_sha="a"*40, run_id="48105659700")
    assert result["rows"] == [] and result["observationCount"] == 0
    assert result["nativeBuildEnvironmentBlockCount"] == 1, result
    row = result["nativeBuildEnvironmentBlocks"][0]
    assert row["provider"] == "demo" and row["fixture"] == "jujutsu-kaisen-s01e01"
    assert row["sourceNiakvioSha"] == "a"*40
    assert row["nativeRunId"] == "48105659700"
    assert row["manifestScope"] == "manifest.json"
    assert row["manifestProviderSha256"]
    assert row["providerExecuted"] is False
    assert row["providerJsMutationAllowed"] is False
    assert row["publicationAuthority"] is False
    assert "PRIVATE" not in json.dumps(result) and "repo.maven" not in json.dumps(result)
    retained = mod.merge(result, [], source_root=root,
                         source_sha="b"*40, run_id="48105659701")
    assert retained["nativeBuildEnvironmentBlockCount"] == 1
    assert retained["nativeBuildEnvironmentBlocks"] == result["nativeBuildEnvironmentBlocks"]
    duplicate = mod.merge(result, [gradle_report], source_root=root,
                          source_sha="a"*40, run_id="48105659700")
    assert duplicate["nativeBuildEnvironmentBlockCount"] == 1
    for change in (
        {"providerExecuted": True}, {"proofAuthority": True},
        {"providerJsMutationAllowed": True}, {"publicationAuthority": True},
        {"nativePlaybackAuthority": True}, {"rawAddressRetained": True},
        {"cause": "provider_extraction_failed"},
        {"phase": "player_runtime"},
        {"fixture": "private/?token=SECRET"},
        {"provider": "another-provider"},
    ):
        altered = dict(gradle_report)
        altered["nativeBuildEnvironmentBlockDiagnostics"] = [{**gradle_block, **change}]
        assert mod.merge({}, [altered], source_root=root,
                         source_sha="a"*40, run_id="48105659700")[
                             "nativeBuildEnvironmentBlockCount"] == 0, change
    historical_tamper = json.loads(json.dumps(result))
    historical_tamper["nativeBuildEnvironmentBlocks"][0]["proofAuthority"] = True
    assert mod.merge(historical_tamper, [], source_root=root,
                     source_sha="b"*40, run_id="48105659701")[
                         "nativeBuildEnvironmentBlockCount"] == 0
print("NATIVE_GRADLE_MEMORY_TEST_OK environment_block=1 provider_executed=false repairs_certified=0")

print("Brain Android TV emulator exact-SHA feedback and privacy contract passed")
