'use strict';

// Work identity is not a translated title, release year, runtime or media URL.
// Only catalogue IDs in the SAME namespace can identify a work. A crosswalk
// (e.g. TMDB <-> IMDb) must be provided as independently resolved fixture IDs.
const SPECS=Object.freeze({
  tmdb:{keys:['tmdbId','tmdb_id'],pattern:/^[1-9]\d{0,15}$/},
  imdb:{keys:['imdbId','imdb_id'],pattern:/^tt\d{7,10}$/},
  tvdb:{keys:['tvdbId','tvdb_id'],pattern:/^[1-9]\d{0,15}$/},
  anilist:{keys:['anilistId','anilist_id'],pattern:/^[1-9]\d{0,15}$/},
  mal:{keys:['malId','mal_id'],pattern:/^[1-9]\d{0,15}$/},
});
function normalizedId(namespace,raw){
  if(typeof raw!=='string'&&typeof raw!=='number')return '';
  const spec=SPECS[namespace];
  if(!spec)return '';
  const v=String(raw).trim().toLowerCase().replace(new RegExp('^'+namespace+':'),'');
  return spec.pattern.test(v)?v:'';
}
function fixtureIds(fixture){
  const expected={};
  for(const [namespace,spec] of Object.entries(SPECS)){
    const containers=[fixture,fixture?.externalIds,fixture?.external_ids];
    for(const obj of containers){
      if(!obj||typeof obj!=='object')continue;
      for(const key of spec.keys){
        const id=normalizedId(namespace,obj[key]);
        if(id){expected[namespace]=id;break;}
      }
      if(expected[namespace])break;
    }
  }
  return expected;
}
function sourceIds(stream){
  const authority=String(stream?.niakvioIdentityAuthority||'');
  // The official worker strips these authority fields unless the provider's
  // managed source code proves it owns the route. Do NOT trust stream.title,
  // generic stream.id or request-derived TMDB presentation metadata.
  const allowed=authority==='tmdb-direct-route-v1'
    ||authority==='provider-source-catalogue-id-v1'
    ||(authority==='source-owned-reader-page-tmdb-v1'
       &&stream?.niakvioIdentitySourcePageMatched===true);
  if(!allowed)return {};
  const out={};
  if(authority==='source-owned-reader-page-tmdb-v1'){
    const id=normalizedId('tmdb',stream?.niakvioIdentityTmdbId);
    const imdb=normalizedId('imdb',stream?.niakvioIdentityImdbId);
    if(id)out.tmdb=id;
    if(imdb)out.imdb=imdb;
    return out;
  }
  if(authority==='tmdb-direct-route-v1'){
    const id=normalizedId('tmdb',stream?.niakvioIdentityTmdbId);
    if(id)out.tmdb=id;
    return out;
  }
  for(const [namespace,key] of [
    ['tmdb','niakvioIdentityTmdbId'],['imdb','niakvioIdentityImdbId'],
    ['tvdb','niakvioIdentityTvdbId'],['anilist','niakvioIdentityAnilistId'],
    ['mal','niakvioIdentityMalId'],
  ]){
    const id=normalizedId(namespace,stream?.[key]);
    if(id)out[namespace]=id;
  }
  return out;
}
function kind(value){
  const v=String(value||'').trim().toLowerCase();
  if(v==='movie'||v==='film')return 'movie';
  if(['tv','series','show','anime'].includes(v))return 'tv';
  return '';
}
function integerCoordinate(value,{allowZero=false}={}){
  if(value===null||value===undefined||String(value).trim()==='')return null;
  const n=Number(value);
  return Number.isSafeInteger(n)&&n>=(allowZero?0:1)?n:null;
}
function compareCatalogueIdentity(stream={},fixture={}){
  const wanted=fixtureIds(fixture);
  const observed=sourceIds(stream);
  const overlaps=Object.keys(wanted).filter(key=>Object.hasOwn(observed,key));
  if(!overlaps.length)return {status:'unknown',reason:'catalogue_id_unverified'};
  if(overlaps.some(key=>wanted[key]!==observed[key]))
    return {status:'contradiction',reason:'catalogue_id_mismatch'};
  const expectedKind=kind(fixture?.mediaType||fixture?.type||fixture?.lane);
  const sourceKind=kind(stream?.niakvioIdentityMediaType);
  if(expectedKind&&sourceKind&&expectedKind!==sourceKind)
    return {status:'contradiction',reason:'catalogue_media_type_mismatch'};
  if(expectedKind==='tv'){
    const wantedEpisode=integerCoordinate(fixture?.episode);
    if(wantedEpisode!==null){
      const actualEpisode=integerCoordinate(stream?.niakvioIdentityEpisode);
      const wantedSeason=integerCoordinate(fixture?.season,{allowZero:true});
      const actualSeason=integerCoordinate(stream?.niakvioIdentitySeason,{allowZero:true});
      if(actualEpisode===null||(wantedSeason!==null&&actualSeason===null))
        return {status:'unknown',reason:'episode_coordinates_unverified'};
      if(actualEpisode!==wantedEpisode||(wantedSeason!==null&&actualSeason!==wantedSeason))
        return {status:'contradiction',reason:'catalogue_episode_mismatch'};
    }
  }
  return {status:'match',reason:'matching_catalogue_id',
    namespace:overlaps.length===1?overlaps[0]:'multiple'};
}
module.exports={normalizedId,fixtureIds,sourceIds,compareCatalogueIdentity};
