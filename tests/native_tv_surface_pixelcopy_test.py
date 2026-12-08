#!/usr/bin/env python3
"""PixelCopy exact NuvioTV SurfaceView receipt and visual evidence tests.

Uses synthetic PNGs and a native log envelope, not a fake decoded frame:
checks that the real producer's two app-private PNGs are joined only when
the official in-activity callback and independent exporter agree on fixture.
"""
import importlib.util
import json
import os
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts/native_tv_surface_ownership.py"
VISUAL = ROOT / "scripts/native_tv_visual_probe.py"
GENERATOR = ROOT / "scripts/native_player_diagnostics_codegen.py"
EXPORT = ROOT / "scripts/export_native_player_live_frames.sh"


def png(path, color):
    width, height = 88, 88
    rows = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            row.extend(color(x, y))
        rows.append(b'\x00' + row)
    def chunk(tag, payload):
        return struct.pack('>I', len(payload))+tag+payload+struct.pack('>I',zlib.crc32(tag+payload)&0xffffffff)
    head = struct.pack('>IIBBBBB',width,height,8,2,0,0,0)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',head)+chunk(b'IDAT',zlib.compress(b''.join(rows)))+chunk(b'IEND',b''))


def markers(fixture, frames=2, false_auth=False):
    return (
        'FIELD_NATIVE_SURFACE_FRAME_CAPTURE client=tv fixture='+fixture+
        f' frames={frames} source=official_player_surface_pixelcopy status=copied '
        'during_player=true proof_authority='+('true' if false_auth else 'false')+
        ' publication_authority=false\n'
        'FIELD_NATIVE_SURFACE_FRAME_EXPORT status=exported client=tv fixture='+fixture+
        f' frames={frames} source=official_player_surface_pixelcopy '
        'proof_authority=false publication_authority=false\n'
    )


def gate(log, folder, fixture):
    return subprocess.run([sys.executable,str(GATE),'--log',str(log),'--folder',str(folder),
                           '--fixture',fixture],capture_output=True,text=True,cwd=ROOT,timeout=18)


with tempfile.TemporaryDirectory(prefix='niakvio-tv-surface-') as name:
    root = Path(name)
    fixture = 'actual-work-2026'
    folder = root / fixture
    folder.mkdir()
    log = root / f'tv-native-corpus-{fixture}.log'
    visible = lambda x, y: (120, 75, 190) if (x+y)%4 else (20, 200, 80)
    later = lambda x, y: visible(x+1,y)
    png(folder/'official-video-surface-0.png', visible)
    png(folder/'official-video-surface-1.png', later)
    # UI screenshot can remain black even when the real surface is bright;
    # PixelCopy has the authority to describe *only* its observed pixels.
    png(folder/'official-player-live-0.png', lambda x,y: (0,0,0))
    png(folder/'official-player-live-1.png', lambda x,y: (0,0,0))
    # Exercise the actual shell exporter with a simulated authorized
    # run-as scope; don't merely inspect its source for a new filename.
    app_private = root / 'app-private'
    app_private.mkdir()
    for i in range(2):
        (app_private / f'niakvio-native-surface-{fixture}-{i}.png').write_bytes(
            (folder/f'official-video-surface-{i}.png').read_bytes())
    fake_bin = root/'bin'
    fake_bin.mkdir()
    fake_adb = fake_bin/'adb'
    fake_adb.write_text("""#!/usr/bin/env bash
if [[ "$1 $2 $3" == "shell pm list" ]]; then
  echo 'instrumentation:com.nuvio.tv.test/test (target=com.nuvio.tv)'
  exit 0
fi
if [[ "$1 $2 $3 $4" == "exec-out run-as com.nuvio.tv cat" ]] &&
   [[ "$5" == cache/niakvio-native-surface-* ]]; then
  cat "$FAKE_SURFACE_DIR/$(basename "$5")"
  exit $?
fi
exit 1
""")
    fake_adb.chmod(0o755)
    export_log=root/'export.log'
    export_log.write_text(
        'FIELD_NATIVE_PLAYER_BEGIN client=tv fixture='+fixture+' index=0\n'+
        markers(fixture).splitlines()[0]+'\n')
    env={**os.environ,'PATH':str(fake_bin)+os.pathsep+os.environ.get('PATH',''),
         'FAKE_SURFACE_DIR':str(app_private)}
    exported=subprocess.run(['bash',str(EXPORT),str(export_log),fixture,
          str(root/'surface-exported'), '1'],env=env,capture_output=True,text=True,timeout=20)
    assert exported.returncode==0, exported.stderr
    assert 'FIELD_NATIVE_SURFACE_FRAME_EXPORT status=exported' in exported.stdout,exported.stdout
    assert 'frames=2 source=official_player_surface_pixelcopy' in exported.stdout,exported.stdout
    assert all((root/'surface-exported'/f'official-video-surface-{i}.png').is_file()
               for i in range(2))
    # Exporter didn't invent UI screenshots merely because PixelCopy worked.
    assert not list((root/'surface-exported').glob('official-player-live-*.png'))
    corrupted=app_private/f'niakvio-native-surface-{fixture}-1.png'
    corrupted.write_bytes(b'\x89PNG\r\n\x1a\n'+b'a'*8192)
    rejected=subprocess.run(['bash',str(EXPORT),str(export_log),fixture,
          str(root/'surface-invalid'), '1'],env=env,capture_output=True,text=True,timeout=20)
    assert rejected.returncode==0,rejected.stderr
    assert 'FIELD_NATIVE_SURFACE_FRAME_EXPORT status=unavailable' in rejected.stdout
    assert 'frames=1 source=official_player_surface_pixelcopy' in rejected.stdout

    log.write_text(
        'FIELD_NATIVE_PLAYER client=tv fixture='+fixture+
        ' provider64=cHVyc3RyZWFt state=ready duration_seconds=1200.1\n'
        'FIELD_NATIVE_PLAYER_LIVE_CAPTURE client=tv fixture='+fixture+
        ' frames=2 during_player=true proof_authority=false\n'
        'FIELD_NATIVE_PLAYER_VISIBLE_ARTIFACT client=tv fixture='+fixture+
        ' frames=2 source=inside_production_player proof_authority=false\n'
        +markers(fixture),encoding='utf-8')
    # The source-scoped gate must independently validate the RAW native
    # PixelCopy and host exporter markers. It cannot trust its own output.
    joined = gate(log,folder,fixture)
    with log.open('a') as f: f.write(joined.stdout)
    assert joined.returncode==0 and 'frames=2' in joined.stdout,joined.stdout
    result = root/'visual.json'
    observation = subprocess.run([sys.executable,str(VISUAL),'--root',str(root),
        '--logs-dir',str(root),'--provider','purstream','--output',str(result)],
        capture_output=True,text=True,cwd=ROOT,timeout=25)
    assert observation.returncode==0,observation.stderr
    report=json.loads(result.read_text())
    row=next(x for x in report['observations'] if x['fixture']==fixture)
    assert row['captureSource']=='official_player_surface_pixelcopy',row
    assert row['foregroundOwner']=='in_player_video_surface',row
    assert row['temporalState']=='changing_visible_scene_candidate',row
    assert row['temporalChangedFraction']>.2,row
    assert row['observability']=='visible_scene_candidate',row
    assert 'official-player-live' not in json.dumps(report)
    assert '_temporal_grid' not in json.dumps(report)
    assert report['proofAuthority'] is False
    assert report['publicationAuthority'] is False

    log.write_text(log.read_text().replace('status=copied','status=surface_unavailable'))
    assert 'frames=0' in gate(log,folder,fixture).stdout
    log.write_text(log.read_text().replace('status=surface_unavailable','status=copied'))
    log.write_text(log.read_text().replace('during_player=true','during_player=false'))
    assert 'frames=0' in gate(log,folder,fixture).stdout
    log.write_text(log.read_text().replace('during_player=false','during_player=true'))
    log.write_text(log.read_text().replace('proof_authority=false','proof_authority=true'))
    assert 'frames=0' in gate(log,folder,fixture).stdout
    log.write_text(log.read_text().replace('proof_authority=true','proof_authority=false'))
    log.write_text(log.read_text().replace('fixture='+fixture,'fixture=other-work'))
    assert 'frames=0' in gate(log,folder,fixture).stdout
    log.write_text(log.read_text().replace('fixture=other-work','fixture='+fixture))
    with log.open('a') as f: f.write(markers(fixture))
    assert 'frames=0' in gate(log,folder,fixture).stdout,'multiple app-private capture attempts must fail closed'
    log.write_text(log.read_text().replace(markers(fixture)+markers(fixture),markers(fixture)))
    (folder/'official-video-surface-1.png').write_bytes(b'\x89PNG\r\n\x1a\n'+b'a'*8192)
    assert 'frames=0' in gate(log,folder,fixture).stdout,'large fake PNG header cannot pass CRC/IDAT'
    assert gate(log,folder,'../../escape').returncode!=0

assert 'android.view.PixelCopy.request(' in GENERATOR.read_text()
assert '640, 360' in GENERATOR.read_text()
assert 'getExternalFilesDir("niakvio-native-tests")' in GENERATOR.read_text()
assert 'valid_surface_png()' in EXPORT.read_text()
assert 'official-video-surface-' in EXPORT.read_text()
assert 'native_tv_surface_ownership.py' in (ROOT/'scripts/run_native_corpus_tv_suite.sh').read_text()
assert 'native_tv_surface_ownership.py' in (ROOT/'scripts/run_native_catalog_fallback_tv.sh').read_text()
for script in ('scripts/export_native_player_live_frames.sh',
               'scripts/run_native_corpus_tv_suite.sh',
               'scripts/run_native_catalog_fallback_tv.sh'):
    assert subprocess.run(['bash','-n',str(ROOT/script)],capture_output=True).returncode==0,script
print('NATIVE_TV_SURFACE_PIXELCOPY_TEST_OK official_surface_wins_over_black_window=true capture_owner=exact_app_private frames=2 spoofed_receipts_rejected=true decoder_certified=false provider_repairs=0')
