#!/usr/bin/env node
'use strict';

// Native analyser and independent provider identity sidecar must use the
// identical rotating+regression+health corpus authority as the Python Labs.
// Keep a single fixture resolver so "unknown rotating fixture" cannot erase
// valid production playback evidence, and so catalogue identity is never
// manufactured from provider-supplied presentation titles.
const path = require('node:path');
const fs = require('node:fs');
const { spawnSync } = require('node:child_process');

const SAFE_SLUG=/^[a-z0-9][a-z0-9-]{0,127}$/;
function canonicalFixture(root, slug) {
  slug=String(slug||'').trim();
  if(!SAFE_SLUG.test(slug))throw new Error('invalid canonical fixture slug');
  const script=path.join(path.resolve(root),'scripts','rotating_corpus.py');
  if(!fs.existsSync(script))throw new Error('canonical fixture registry not found');
  let child;
  for(const executable of ['python3','python']) {
    child=spawnSync(executable,[script,'fixture',slug],{
      cwd:root,encoding:'utf8',timeout:12000,maxBuffer:128*1024,
      windowsHide:true,
    });
    if(!child.error||child.error.code!=='ENOENT')break;
  }
  if(!child||child.error||child.status!==0)throw new Error('unknown canonical fixture: '+slug);
  let row;
  try {row=JSON.parse(String(child.stdout||''));}
  catch {throw new Error('invalid canonical fixture JSON: '+slug);}
  if(!row||typeof row!=='object'||Array.isArray(row)
     ||row.slug!==slug||!['movie','tv','anime'].includes(row.lane)
     ||!/^[0-9]{1,14}$/.test(String(row.tmdbId||''))) {
    throw new Error('canonical fixture contract mismatch: '+slug);
  }
  return row;
}
module.exports={canonicalFixture};
