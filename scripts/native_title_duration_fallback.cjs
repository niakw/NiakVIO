'use strict';
// A secondary identity witness, never a substitute for actually decoded media.
// Title must be proven provider-owned in the caller, not copied from the TMDB UI.
function positiveDuration(value) {
  return typeof value==='number' && Number.isFinite(value)
    && value>=60 && value<=43200;
}
function titleDurationFallback({
  titleMatched=false, expectedSeconds=null, playedSeconds=null,
  mediaType='', episodeCoordinatesVerified=false, releaseAmbiguous=false,
  durationComplete=true,
}={}) {
  if(titleMatched!==true) return {status:'unknown',reason:'source_title_unverified'};
  if(releaseAmbiguous===true) return {status:'unknown',reason:'ambiguous_same_title_release'};
  if(durationComplete!==true) return {status:'unknown',reason:'media_duration_incomplete'};
  if(!positiveDuration(expectedSeconds)||!positiveDuration(playedSeconds))
    return {status:'unknown',reason:'media_duration_unverified'};
  const deviation=Math.abs(playedSeconds-expectedSeconds)/expectedSeconds;
  if(deviation>0.20+Number.EPSILON)
    return {status:'unknown',reason:'duration_outside_20pct'};
  const tier=deviation<=0.10+Number.EPSILON?'10pct':'20pct';
  const category=String(mediaType||'').trim().toLowerCase();
  if(!['movie','tv','anime','series'].includes(category))
    return {status:'candidate',reason:'media_category_unverified',tier};
  if(category!=='movie'&&episodeCoordinatesVerified!==true)
    return {status:'candidate',reason:'episode_coordinates_unverified',tier};
  return {status:'match',reason:'source_title_duration_'+tier,tier};
}
module.exports={titleDurationFallback,positiveDuration};
