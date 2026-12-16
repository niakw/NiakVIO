#!/usr/bin/env python3
"""Source-owned API catalogue title + exact returned TV media path, generated JS."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("provider_base_store", ROOT / "scripts/provider_base_store.py")
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
generated = mod.build_clean_provider_seed(
    "synthetic",
    {"name": "Synthetic", "supportedTypes": ["movie", "tv", "anime"]},
    known_site="https://catalogue.test",
    provider_model={"strategy": "api_stream_resolver", "officialSite": "https://catalogue.test"},
).decode("utf-8")
assert generated.count("NIAKVIO_PROVIDER_API_RECIPE_SOURCE_COORDINATE_V22") == 1
call = "return _spv36ApiRecipeProvenEpisode(rows, providerMatch, meta, media, season, episode);"
assert generated.count(call) == 2, generated.count(call)
baseline = generated.replace(call, "return rows;")
runner = r"""
const fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(process.argv[2],'utf8');
const mode=process.argv[3]||'positive';
let searched=false,played=false;
const movie=mode.startsWith("movie");
const meta=movie
  ? {name:"Oppenheimer",title:"Oppenheimer",release_date:"2023-07-21",year:"2023"}
  : {name:"Breaking Bad",title:"Breaking Bad",first_air_date:"2008-01-20",year:"2008"};
const model={providerId:"synthetic",displayName:"Synthetic",strategy:"api_stream_resolver",
 sourceRuntimeFamily:"tmdb-direct-api",supportedTypes:["tv"],
 officialSite:"https://catalogue.test",origins:["https://catalogue.test"],routes:[],
 apiRecipe:{base:"https://api.catalogue.test/api/v1",
   searchRoute:"/search-bar/search/{query}",
   episodeRoute:"/stream/{id}/episode?season={season}&episode={episode}",
   movieRoute:mode==="movie-unbound-route"?"/stream/{tmdbId}":"/stream/{id}",
   idFields:["id"],titleFields:["title"],yearFields:["release_date"],
   sourceFields:["stream_url","url"],strictIdentity:true,directSourcesOnly:true,
   allowGenericFallback:false}};
if(movie)model.supportedTypes=["movie"];
const sandbox={
 module:{exports:{}},exports:{}, URL, URLSearchParams, Date, Promise, AbortController,
 setTimeout, clearTimeout, __nuvioMediaContext:{tmdbId:movie?"872585":"1396",tmdbNamespace:movie?"movie":"tv",tmdbMetadata:meta},
 __nuvioIdentityPolicyV1:{
   catalogueScore:({title})=>title?100:-1,
   htmlIdentityOk:()=>true
 },
 fetch:async(input,init={})=>{
   const url=String(input);let body={};
   if(url.includes("/search-bar/search/")){
     searched=true;
     body={data:{items:[{id:mode==="movie-missing-id"?"":"2466",
      title:mode==="wrong-title"?"Wrong Show":
        (mode==="movie-wrong-title"?"Barbie":movie?"Oppenheimer":"Breaking Bad"),
      release_date:mode==="wrong-year"?"2015-03-01":
        (mode==="movie-wrong-year"?"2014-01-01":
        (mode==="no-year"||mode==="movie-no-year"?"":movie?"2023-07-21":"2008-01-20")),
      type:mode==="movie-wrong-type"?"tv":movie?"movie":"tv"}]}};
   }else if(movie && url.includes("/stream/2466") && !url.includes("/episode")){
     played=true;
     body={data:{items:[{stream_url:"https://cdn.test/opaque/movie/master.m3u8"}]}};
   }else if(url.includes("/stream/2466/episode")){
     played=true;
     const path=mode==="wrong-episode"?"S01/E02":
       mode==="wrong-season"?"S02/E01":"S01/E01";
     const media=mode==="wrong-id"?"1397": "1396";
     const out=mode==="generic"?"https://cdn.test/opaque/master.m3u8":
       "https://cdn.test/tv/"+media+"-token/"+path+"/master.m3u8";
     body={data:{items:[{stream_url:out}]}};
   }else throw Error("unplanned "+url);
   return {ok:true,status:200,url,headers:{get:(k)=>k.toLowerCase()==="content-type"?"application/json":null},
    json:async()=>body,text:async()=>JSON.stringify(body)};
 }
};
sandbox.globalThis=sandbox;
vm.runInNewContext(source+"\nconst NIAKVIO_PROVIDER_MODEL="+JSON.stringify(model)+";",sandbox,{timeout:5000});
(async()=>{
 const streams=await sandbox.module.exports.getStreams(movie?"872585":"1396",movie?"movie":"tv",1,1);
 process.stdout.write(JSON.stringify({searched,played,streams}));
})().catch(err=>{console.error(err.stack||err);process.exit(1)});
"""
with tempfile.TemporaryDirectory(prefix="provider-api-source-") as directory:
    tmp = Path(directory)
    source = tmp / "new.cjs"
    previous = tmp / "old.cjs"
    script = tmp / "run.cjs"
    source.write_text(generated, encoding="utf-8")
    previous.write_text(baseline, encoding="utf-8")
    script.write_text(runner, encoding="utf-8")
    subprocess.run(["node", "--check", str(source)], cwd=ROOT, timeout=15, check=True)

    def run(file: Path, mode: str) -> dict:
        proc = subprocess.run(
            ["node", str(script), str(file), mode],
            cwd=ROOT, text=True, capture_output=True, timeout=25,
        )
        assert proc.returncode == 0, (mode, proc.stdout, proc.stderr)
        return json.loads(proc.stdout)

    old = run(previous, "positive")
    good = run(source, "positive")
    assert old["searched"] and old["played"] and good["searched"] and good["played"]
    assert old["streams"] and good["streams"], (old, good)
    assert not old["streams"][0].get("niakvioIdentityAuthority"), old
    row = good["streams"][0]
    assert row["niakvioIdentityAuthority"] == "provider-source-coordinate-v1", good
    assert row["niakvioIdentitySourceTitle"] == "Breaking Bad", good
    assert row["niakvioIdentityMediaType"] == "tv"
    assert row["niakvioIdentitySeason"] == 1 and row["niakvioIdentityEpisode"] == 1
    assert row["niakvioPresentationOnly"] is True
    assert row["url"] == old["streams"][0]["url"]
    for mode in ("wrong-title", "wrong-year", "no-year", "wrong-id", "wrong-season", "wrong-episode", "generic"):
        denied = run(source, mode)
        assert denied["streams"], mode
        assert all(not x.get("niakvioIdentityAuthority") for x in denied["streams"]), (mode, denied)
    movie = run(source, "movie")
    assert movie["searched"] and movie["played"] and movie["streams"], movie
    item = movie["streams"][0]
    assert item["niakvioIdentityAuthority"] == "provider-source-catalogue-movie-v1", movie
    assert item["niakvioIdentitySourceTitle"] == "Oppenheimer", movie
    assert item["niakvioIdentitySourceYear"] == "2023", movie
    assert item["niakvioIdentitySourceCatalogueBound"] is True, movie
    assert item["niakvioIdentityMediaType"] == "movie", movie
    assert item["niakvioPresentationOnly"] is True, movie
    for variant in ("movie-wrong-title", "movie-wrong-year", "movie-no-year",
                    "movie-wrong-type"):
        denied = run(source, variant)
        assert denied["streams"], (variant, denied)
        assert not denied["streams"][0].get("niakvioIdentityAuthority"), (variant, denied)
    missing_id = run(source, "movie-missing-id")
    assert missing_id["streams"] == [], missing_id
    unbound = run(source, "movie-unbound-route")
    assert unbound["streams"] == [], unbound
    print("ProviderBase metadata identity: Oppenheimer title+year+catalogue-id route bound; 6 movie negatives and 7 TV negatives; native media not certified")
