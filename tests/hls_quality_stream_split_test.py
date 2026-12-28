#!/usr/bin/env python3
"""HLS master qualities become individual fixed-quality streams.

A master with separate audio renditions keeps its audio/subtitle EXT-X-MEDIA
lines in a single-variant HLS playlist so the selected quality does not lose
sound. Masters without external renditions use their child media playlist URL.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from apply_provider_overrides import apply_overrides  # noqa: E402

PROVIDER = (
    "module.exports={getStreams:async()=>[{name:'Test',title:'Test',"
    "url:'https://media.example/'+(globalThis.__mode||'plain')+'/master.m3u8',"
    "quality:'Adaptive',headers:{Referer:'https://player.example/'}}]};\n"
)
SOURCE = (
    "/* BEGIN NIAKVIO_PROVIDER */\n"
    "/* NIAKVIO_PROVIDER_BASE_OWNED_V3 */\n"
    + PROVIDER
    + "/* END NIAKVIO_PROVIDER */\n"
)
payload, _records = apply_overrides("generic-core-test", SOURCE.encode("utf-8"), phase="discovery")

RUNNER = r"""
const vm=require('vm'),fs=require('fs');
const source=fs.readFileSync(process.argv[2],'utf8');
const mode=process.argv[3];
const audio=[
  '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="aud",NAME="Français",LANGUAGE="fr",DEFAULT=YES,URI="audio-fr.m3u8"',
  '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="aud",NAME="English",LANGUAGE="en",AUTOSELECT=YES,URI="audio-en.m3u8"'
].join('\n');
const plain=[
  '#EXTM3U','#EXT-X-VERSION:6',
  '#EXT-X-STREAM-INF:BANDWIDTH=2500000,RESOLUTION=1920x1080,CODECS="avc1.640028,mp4a.40.2"',
  'video-1080.m3u8',
  '#EXT-X-STREAM-INF:BANDWIDTH=6200000,RESOLUTION=3840x2160,CODECS="hvc1.1.6.L150,mp4a.40.2"',
  'video-2160.m3u8'
].join('\n');
const withAudio=[
  '#EXTM3U','#EXT-X-VERSION:6',audio,
  '#EXT-X-STREAM-INF:BANDWIDTH=2500000,RESOLUTION=1920x1080,AUDIO="aud",CODECS="avc1.640028,mp4a.40.2"',
  'video-1080.m3u8',
  '#EXT-X-STREAM-INF:BANDWIDTH=6200000,RESOLUTION=3840x2160,AUDIO="aud",CODECS="hvc1.1.6.L150,mp4a.40.2"',
  'video-2160.m3u8'
].join('\n');
const media='#EXTM3U\n#EXT-X-TARGETDURATION:120\n#EXTINF:120,\nseg.ts\n#EXT-X-ENDLIST\n';
function headers(ct){return {get:k=>String(k).toLowerCase()==='content-type'?ct:''}}
function txt(url,body,ct='application/vnd.apple.mpegurl'){return {ok:true,status:200,url,headers:headers(ct),text:async()=>body}}
function bytes(url,buf,ct='video/mp2t'){return {ok:true,status:206,url,headers:headers(ct),arrayBuffer:async()=>buf.buffer.slice(buf.byteOffset,buf.byteOffset+buf.byteLength)}}
const sandbox={module:{exports:{}},exports:{},URL,AbortController,setTimeout,clearTimeout,Uint8Array,TextDecoder,encodeURIComponent,decodeURIComponent,console};
sandbox.globalThis=sandbox;
sandbox.__mode=mode;
sandbox.__native_fetch=function(){};
sandbox.__nuvioCoreGetTmdbDataV1=async()=>({state:'ok',metadata:{title:'Interstellar',release_date:'2014-11-05',runtime:169,original_language:'en'}});
sandbox.fetch=async function(url){
 const u=String(url);
 if(u.includes('/master.m3u8'))return txt(u,mode==='audio'?withAudio:plain);
 if(/\/(?:video-(?:1080|2160)|audio-fr|audio-en)\.m3u8$/.test(u))return txt(u,media);
 if(u.endsWith('/seg.ts')){const b=Buffer.alloc(376);b[0]=0x47;b[188]=0x47;return bytes(u,new Uint8Array(b));}
 throw new Error('unexpected '+u);
};
vm.runInNewContext(source,sandbox,{timeout:20000});
sandbox.module.exports.getStreams({tmdbId:'157336',mediaType:'movie'}).then(rows=>{
 console.log(JSON.stringify(rows.map(r=>({name:r.name,title:r.title,quality:r.quality,resolution:r.resolution,url:r.url,adaptive:r.adaptive,marker:r.__nuvioFixedVariantHlsV1===true}))));
}).catch(e=>{console.error(e);process.exit(1)});
"""


def run(mode: str) -> list[dict]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        bundle = root / "bundle.cjs"
        runner = root / "runner.cjs"
        bundle.write_bytes(payload)
        runner.write_text(RUNNER, encoding="utf-8")
        result = subprocess.run(
            ["node", str(runner), str(bundle), mode],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
    assert result.returncode == 0, result.stdout + "\n" + result.stderr
    return json.loads(result.stdout.strip())


plain_rows = run("plain")
assert len(plain_rows) == 2, plain_rows
assert {row["quality"] for row in plain_rows} == {"1080p", "2160p"}, plain_rows
assert {row["resolution"] for row in plain_rows} == {"1920x1080", "3840x2160"}, plain_rows
assert all("/video-" in row["url"] and row["url"].startswith("https://media.example/") for row in plain_rows), plain_rows
assert not any("Adaptive" in row["title"] for row in plain_rows), plain_rows
assert not any(row.get("adaptive") for row in plain_rows), plain_rows

audio_rows = run("audio")
assert len(audio_rows) == 2, audio_rows
assert {row["quality"] for row in audio_rows} == {"1080p", "2160p"}, audio_rows
assert not any("Adaptive" in row["title"] for row in audio_rows), audio_rows
for row in audio_rows:
    assert row["url"].startswith("data:application/vnd.apple.mpegurl;charset=utf-8,%23EXTM3U"), row
    assert row["marker"] is True, row
    playlist = __import__("urllib.parse").parse.unquote(row["url"].split(",", 1)[1])
    assert playlist.count("#EXT-X-STREAM-INF") == 1, playlist
    assert "#EXT-X-MEDIA:TYPE=AUDIO" in playlist, playlist
    assert "URI=\"https://media.example/audio/audio-fr.m3u8\"" in playlist, playlist
    assert "URI=\"https://media.example/audio/audio-en.m3u8\"" in playlist, playlist
    expected = "https://media.example/audio/video-1080.m3u8" if row["quality"] == "1080p" else "https://media.example/audio/video-2160.m3u8"
    assert expected in playlist, playlist
    other = "video-2160.m3u8" if row["quality"] == "1080p" else "video-1080.m3u8"
    assert other not in playlist, playlist

print("HLS quality split passed: plain child URLs + audio-preserving single-variant masters")
