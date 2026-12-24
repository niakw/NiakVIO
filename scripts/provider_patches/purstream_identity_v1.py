#!/usr/bin/env python3
"""Purstream source-owned TMDB URL identity proof.

The Purstream API search is title based and returns provider-local IDs.  The
typed stream endpoint then returns a source-owned media URL whose path carries
the canonical TMDB movie/TV identifier (and exact S/E coordinates for TV).
This Lego only annotates rows whose *server-returned* URL path matches the
requested TMDB identifier (and exact S/E for episodic media).  It does not
trust request-injected IDs, display titles, durations or media filenames.
"""
from __future__ import annotations

from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.PURSTREAM.IDENTITY.V1"
MARKER = "NIAKVIO_PURSTREAM_SOURCE_TMDB_IDENTITY_V1"

WRAPPER = r'''
/* NIAKVIO_PURSTREAM_SOURCE_TMDB_IDENTITY_V1 */
;(function(){
  "use strict";
  try{
    if(typeof module==="undefined"||!module.exports||typeof module.exports.getStreams!=="function")return;
    var original=module.exports.getStreams;
    if(original.__niakvioPurstreamIdentityV1)return;
    function txt(v){return String(v==null?"":v).trim()}
    function mediaType(v){v=txt(v).toLowerCase();if(v==="series")v="tv";return v}
    function attach(rows,tmdbId,type,season,episode){
      var wanted=txt(tmdbId),mt=mediaType(type);
      if(!Array.isArray(rows)||!rows.length||!/^[1-9]\d{0,15}$/.test(wanted))return rows;
      if(mt!=="movie"&&mt!=="tv"&&mt!=="anime")return rows;
      var s=Number(season),e=Number(episode);
      if(mt!=="movie"&&(!Number.isInteger(s)||s<0||s>999||!Number.isInteger(e)||e<1||e>9999))return rows;
      return rows.map(function(row){
        if(!row||typeof row!=="object"||!row.url)return row;
        var path="";
        try{path=decodeURIComponent(new URL(txt(row.url)).pathname||"")}catch(_e){return row}
        if(mt==="movie"){
          var mm=path.match(/(?:^|\/)(?:movies?|films?)\/([1-9]\d{0,15})(?:-[a-z0-9]{1,32})?(?:\/|$)/i);
          if(!mm||mm[1]!==wanted)return row;
        }else{
          var tm=path.match(/(?:^|\/)(?:tv|series|shows)\/([1-9]\d{0,15})(?:-[a-z0-9]{1,32})?\/S0*(\d{1,3})\/E0*(\d{1,4})(?:\/|$)/i);
          if(!tm||tm[1]!==wanted||Number(tm[2])!==s||Number(tm[3])!==e)return row;
        }
        var out=Object.assign({},row,{
          niakvioIdentityAuthority:"provider-source-catalogue-id-v1",
          niakvioIdentityTmdbId:wanted,
          niakvioIdentityMediaType:mt,
          niakvioPresentationOnly:true
        });
        if(mt!=="movie"){out.niakvioIdentitySeason=s;out.niakvioIdentityEpisode=e}
        return out;
      });
    }
    async function wrapped(tmdbId,mediaType,season,episode){
      var rows=await original.apply(this,arguments);
      try{return attach(rows,tmdbId,mediaType,season,episode)}catch(_e){return rows}
    }
    wrapped.__niakvioPurstreamIdentityV1=true;
    module.exports.getStreams=wrapped;
  }catch(_e){}
})();
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        WRAPPER.strip(),
        data={
            "identityAuthority": "provider-source-catalogue-id-v1",
            "identityProof": "server-returned-media-url-tmdb-id-and-exact-se",
            "marker": MARKER,
            "coreFinalOutputOwnership": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
