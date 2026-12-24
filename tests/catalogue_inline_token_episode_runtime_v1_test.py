#!/usr/bin/env python3
"""Actual materialized Anime-Sama Lego: inline matrix/player family differential."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from provider_patches import anime_sama_runtime_v1 as anime  # noqa: E402

# A non-legacy origin isolates the inline source-title fallback: the
# currentEpisodeSources fast path is restricted to the official hosts.
model={"base":"https://animes-sama.test","fallbackBases":[],"languages":["vostfr"],
       "targetStreams":3}
generated=anime.apply(
 'async function getStreams(){return [];}\nmodule.exports={getStreams};\n',
 model)
marker="NIAKVIO_CATALOGUE_INLINE_TOKEN_EPISODE_FAMILY_V1"
assert generated.count(marker)==1
assert "NIAKVIO_CATALOGUE_INLINE_SOURCE_TITLE_SCANNER_V2" in generated
assert "replace(/<[^>]*>/g" not in generated
assert "INLINE_EPISODE_SCRIPT_PLACEHOLDER" not in generated
oldCall='if(!rows.length&&q.type!=="movie")rows=await inlineEpisodeSources(base,s,language,q,expectedTitles);'
assert generated.count(oldCall)==1
baseline=generated.replace(oldCall,"",1)

runner=r"""
const fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(process.argv[2],'utf8');
const mode=process.argv[3],requestedEpisode=Number(process.argv[4]||2);
const calls=[],base='https://animes-sama.fr';
const payload = '<script>var eps1=["lien:A1","lien:A2"]; var eps2=["lien:B1","lien:B2"]; var eps3=["","lien:C2"]; var epsJeton="PRIVATE_JETON_FIXTURE";</script>';
const title=mode==='wrong-title'?'One Piece':
 mode==='nested-title'?'Jujutsu <span>Kaisen</span>':
 mode==='attribute-title'?'<span title="Jujutsu Kaisen">One Piece</span>':
 mode==='malformed-title'?'Jujutsu <span title="unterminated>Kaisen':
 'Jujutsu Kaisen';
const html='<html><h1>'+title+'</h1>'+payload+'</html>';
const respond=(url,body,ok=true,kind='text/html')=>({ok,status:ok?200:404,url,
 headers:{get:()=>kind},text:async()=>body,json:async()=>JSON.parse(body)});
const fetch=async (url,init={})=>{
 url=String(url);calls.push(url);
 const p=new URL(url),q=p.pathname+p.search;
 if(/\/episodes\.js$/.test(p.pathname))return respond(url,'',false);
 if(/\/saison1\/vostfr\/$/.test(p.pathname)){
   if(mode.startsWith('search-')&&!p.pathname.includes('/jjk-2018/'))return respond(url,'',false);
   return respond(url,mode==='empty-html'?'<html><h1>Jujutsu Kaisen</h1></html>':
     mode==='no-jeton'?html.replace('epsJeton','missing'):html);
 }
 if(p.pathname==='/catalogue/' && p.searchParams.has('search')){
   const card=(mode==='search-wrong')
     ?'<div id="list_catalog"><div data-nom="One Piece" data-url="/catalogue/one-piece/"></div></div>'
     :'<div id="list_catalog"><div data-url="/catalogue/jjk-2018/" data-nom="Jujutsu Kaisen"></div></div>';
   const rendered=(mode==='search-hostile')
     ?'<div data-nom="Jujutsu Kaisen" data-url="https://attacker.invalid/catalogue/jjk-2018/"></div>'
     :card;
   const final=mode==='search-redirect'?'https://attacker.invalid/catalogue/?search=jjk':url;
   return respond(final,rendered);
 }
 if(p.pathname==='/api/lien.php'){
  if(mode==='api-403')return respond(url,'',false);
  const id=p.searchParams.get('l');
  const player=mode==='private-player'?'https://127.0.0.1/embed':
    'https://players.test/'+id;
  return respond(url,JSON.stringify({u:player}),true,'application/json');
 }
 return respond(url,'',false);
};
const sandbox={module:{exports:{}},exports:{},fetch,_fetch:fetch,URL,URLSearchParams,Date,Promise,console,AbortController,setTimeout,clearTimeout,
 __nuvioCoreGetTmdbDataV1:async()=>({metadata:{title:'Jujutsu Kaisen',aliases:['Jujutsu Kaisen']}}),
 _crawlDirectMedia:async(players)=>[{url:'https://cdn.test'+new URL(players[0]).pathname+'/master.m3u8',name:'Player'}],
 _directMedia:()=>false
};
sandbox.globalThis=sandbox;
vm.runInNewContext(source,sandbox,{timeout:5000});
(async()=>{
 const rows=await sandbox.__niakvioProviderRuntimeResolverV1.resolve(['95479','anime',1,requestedEpisode]);
 process.stdout.write(JSON.stringify({
  urls:rows.map(r=>r.url),langs:rows.map(r=>r.language),
  apiIds:calls.filter(x=>x.includes('/api/lien.php')).map(x=>new URL(x).searchParams.get('l')),
  apiCount:calls.filter(x=>x.includes('/api/lien.php')).length,
  calledWrongSlot:calls.some(x=>x.includes('/api/lien.php')&&/l=(?:A1|B1)/.test(x))
 }));
})().catch(err=>{console.error(err.stack||err);process.exit(1)});
"""
with tempfile.TemporaryDirectory(prefix="inline-episode-lego-") as directory:
    d=Path(directory);source=d/"source.cjs";old=d/"old.cjs";script=d/"probe.cjs"
    source.write_text(generated,encoding="utf-8")
    old.write_text(baseline,encoding="utf-8")
    script.write_text(runner,encoding="utf-8")
    subprocess.run(["node","--check",str(source)],check=True,cwd=ROOT,timeout=12)
    def replay(path:Path,mode:str,episode:int=2)->dict:
        proc=subprocess.run(["node",str(script),str(path),mode,str(episode)],cwd=ROOT,
                            capture_output=True,text=True,timeout=20)
        assert proc.returncode==0,(mode,proc.stdout,proc.stderr)
        return json.loads(proc.stdout)
    assert replay(old,"positive")["urls"]==[]
    positive=replay(source,"positive")
    assert positive["apiIds"]==["A2","B2","C2"],positive
    assert len(positive["urls"])==3 and set(positive["langs"])=={"VOSTFR"},positive
    assert not positive["calledWrongSlot"]
    searchPositive=replay(source,"search-positive")
    assert searchPositive["apiIds"]==["A2","B2","C2"],searchPositive
    assert len(searchPositive["urls"])==3,searchPositive
    for mode in ("search-wrong","search-hostile","search-redirect"):
        noResult=replay(source,mode)
        assert not noResult["urls"],(mode,noResult)

    nested=replay(source,"nested-title")
    assert nested["apiIds"]==["A2","B2","C2"] and len(nested["urls"])==3,nested
    assert replay(source,"positive",1)["apiIds"]==["A1","B1"]
    assert replay(source,"positive",3)["apiCount"]==0
    for mode in ("wrong-title","attribute-title","malformed-title","no-jeton","empty-html","api-403","private-player"):
        negative=replay(source,mode)
        assert not negative["urls"],(mode,negative)
    print("INLINE_EPISODE_LEGO_V1 baseline=0 direct=3 search_cards=3 E2 slots E1=2 E3=0 eight negatives; compiled managed JS; terminal stub only; no native playback")
