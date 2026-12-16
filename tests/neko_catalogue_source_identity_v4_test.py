#!/usr/bin/env python3
"""Actual candidate Lego: reject unrelated Neko-Sama search-default media."""
from __future__ import annotations
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
sys.path.insert(0,str(ROOT/"scripts/provider_patches"))
import neko_sama_runtime_v1 as neko  # noqa: E402

cfg={"mode":"neko_wp","base":"https://animes-sama.su","provider":"neko-sama",
     "name":"Neko-Sama","userAgent":"Mozilla/5.0 NiakVIO-test"}
source=neko._neko_wrapper().replace("MARKER_PLACEHOLDER",neko.MARKER).replace(
 "CONFIG_PLACEHOLDER",json.dumps(cfg,separators=(",",":")))
assert "NIAKVIO_ANIME_CATALOGUE_SOURCE_TITLE_GATE_V1" in source
assert "NIAKVIO_NEKO_SOURCE_EPLISTER_COORDINATE_V4" in source
assert "nekoSourceSeason" in source and "nekoEpisodeMatches" in source
old=source.replace(
 'if(nekoCandidateScore(u,title,meta.season)<65||!nekoSeasonCompatible(u,meta.season))continue;',
 '',1).replace(
 'var sourceTitle=catalogueSourceTitle(h,meta.aliases);if(!sourceTitle)continue;',
 'var sourceTitle="";',1).replace(
 'if(!directTitle)continue;', '',1)
assert source != old
runner=r"""
const fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(process.argv[2],'utf8');
const mode=process.argv[3],requested="Super Dragon Ball Heroes",calls=[];
const pad='<!-- source HTML extension -->'.repeat(60);
const anchor="/anime/one-piece-saga-1-east-blue/";
const good="/anime/super-dragon-ball-heroes-saison-1/";
const spoof="https://attacker.example/anime/super-dragon-ball-heroes-saison-1/?forward=https://animes-sama.su";
function episodePage(title,series,ep=1){
 if(mode==='match-vf')title+=' - VF';
 if(mode==='match-season-vf')title+=' - Saison 1 VOSTFR';
 if(mode==='wrong-title-vf')title+=' Z - VF';
 const pathEpisode=mode==='wrong-number' ? ep+1 : ep;
 return '<html><h1>'+title+'</h1><ul class="eplister"><a href="'+series.replace(/\/$/,'')+'-episode-'+pathEpisode+'/"><div class="epl-num">'+ep+'</div></a></ul>'+pad+'</html>';
}
function epBody(kind){
 const embed='<iframe src="https://player.test/'+kind+'"></iframe>';
 const token=Buffer.from(embed,'utf8').toString('base64');
 return '<div class="server-group"><label>VF</label><button onclick="loadMi({value:\''+token+'\'})"></button></div>'+pad;
}
const responses = {};
responses[anchor]=episodePage("One Piece",anchor);
responses["/anime/super-dragon-ball-heroes/"]= ['match','match-vf','match-season-vf','wrong-title-vf'].includes(mode)
 ? episodePage(requested,good)
 : mode==='no-season' || mode==='wrong-number'
 ? episodePage(requested,"/anime/super-dragon-ball-heroes/")
 : mode==='wrong-episode-season'
 ? episodePage(requested,good.replace('saison-1','saison-2'))
 : mode==='no-title'
 ? '<html><ul class="eplister"><a href="'+good+'-episode-1/"><div class="epl-num">1</div></a></ul>'+pad+'</html>'
 : '';
responses[good]= ['match','match-vf','match-season-vf','wrong-title-vf'].includes(mode) ? episodePage(requested,good) :
 mode==='wrong-season' ? episodePage(requested,good.replace('saison-1','saison-2')) : '';
if(mode==='wrong-season')responses['/anime/super-dragon-ball-heroes-saison-2/']=episodePage(requested,good);
responses[good.replace(/\/$/,'')+'-episode-1/']=epBody('correct');
responses["/anime/super-dragon-ball-heroes-episode-1/"]=epBody('correct');
responses["/anime/super-dragon-ball-heroes-episode-2/"]=epBody('wrong');
responses[anchor.replace(/\/$/,'')+'-episode-1/']=epBody('wrong');
const fetch=async (url,opt={})=>{
 url=String(url);calls.push(url);
 const u=new URL(url),q=u.pathname+u.search;
 let content='';
 if(q.startsWith('/?s=')) {
   content=(mode==='origin-spoof' ? '<a href="'+spoof+'">Super Dragon Ball Heroes</a>':'<a href="'+anchor+'">One Piece</a>')+
    (['match','match-vf','match-season-vf','wrong-title-vf'].includes(mode)||mode==='wrong-season' ? '<a href="'+good+'">Super Dragon Ball Heroes</a>':'')+pad;
 } else {
   content=responses[u.pathname]||'';
 }
 return {ok:!!content,status:content?200:404,url,headers:{get:()=> 'text/html'},text:async()=>content};
};
const sandbox={module:{exports:{getStreams:async()=>[]}},exports:{},fetch,
 URL,URLSearchParams,Date,Promise,console,Buffer,atob:(v)=>Buffer.from(v,'base64').toString('utf8'),
 __nuvioMediaContext:{tmdbMetadata:{title:requested,aliases:[requested]},mediaType:'anime'},
 _crawlDirectMedia:async(player)=>[{url:'https://cdn.test/'+(String(player[0]).includes('/wrong')?'wrong':'correct')+'/master.m3u8',name:'Neko',headers:{Referer:'https://player.test/'}}]
};
sandbox.globalThis=sandbox;
vm.runInNewContext(source,sandbox,{timeout:5000});
(async()=>{
 const rows=await sandbox.module.exports.getStreams('80020','anime',1,1);
 process.stdout.write(JSON.stringify({urls:rows.map(x=>x.url),identity:rows.map(x=>({
  authority:x.niakvioIdentityAuthority||'',sourceTitle:x.niakvioIdentitySourceTitle||'',
  season:x.niakvioIdentitySeason??null,episode:x.niakvioIdentityEpisode??null,
  presentation:x.niakvioPresentationOnly===true
 })),calls:calls.map(x=>new URL(x).pathname),foreignFetches:calls.filter(x=>new URL(x).hostname==='attacker.example').length}));
})().catch(err=>{console.error(err.stack||err);process.exit(1)});
"""
with tempfile.TemporaryDirectory(prefix="neko-catalogue-identity-") as d:
 d=Path(d)
 before=d/"before.cjs";after=d/"after.cjs";script=d/"probe.cjs"
 before.write_text(old,encoding="utf-8")
 after.write_text(source,encoding="utf-8")
 script.write_text(runner,encoding="utf-8")
 subprocess.run(["node","--check",str(after)],cwd=ROOT,check=True,timeout=15)
 def replay(path:Path,mode:str)->dict:
  proc=subprocess.run(["node",str(script),str(path),mode],cwd=ROOT,capture_output=True,text=True,timeout=25)
  assert proc.returncode==0,(mode,proc.stdout,proc.stderr)
  return json.loads(proc.stdout)
 previous=replay(before,"wrong-only")
 assert any('/wrong/' in u for u in previous["urls"]),previous
 rejected=replay(after,"wrong-only")
 assert not rejected["urls"],rejected
 assert not any('/one-piece-saga-1-east-blue/' in u for u in rejected["calls"]),rejected
 positive=replay(after,"match")
 assert positive["urls"]==["https://cdn.test/correct/master.m3u8"],positive
 assert positive["identity"]==[{
  "authority":"provider-source-coordinate-v1",
  "sourceTitle":"Super Dragon Ball Heroes",
  "season":1,"episode":1,"presentation":True,
 }],positive
 for mode in ("match-vf","match-season-vf"):
  suffixed=replay(after,mode)
  assert suffixed["urls"]==positive["urls"],(mode,suffixed)
  assert suffixed["identity"]==positive["identity"],(mode,suffixed)
 missing_source_season=replay(after,"no-season")
 assert missing_source_season["urls"]==positive["urls"],missing_source_season
 assert all(not x["authority"] for x in missing_source_season["identity"]),missing_source_season
 assert not any('/one-piece-saga-1-east-blue/' in u for u in positive["calls"]),positive
 spoofed=replay(after,"origin-spoof")
 assert not spoofed["urls"] and spoofed["foreignFetches"]==0,spoofed
 for mode in ("no-title","wrong-season","wrong-number","wrong-episode-season","wrong-title-vf"):
  negative=replay(after,mode)
  assert not negative["urls"],(mode,negative)
 print("NEKO source-owned eplister identity: unrelated show/contradictory link/season rejected, independently sourced title S01E01 preserved, missing season not certified; generated Lego compiled; no native playback asserted")
