'use strict';

const childProcess = require('node:child_process');

const MAX_SAMPLE_BYTES = 1024 * 1024;
const MAX_PROGRESS_BYTES = 4096;

/** Decode one frame from an in-memory prefix. FFmpeg cannot open network/files. */
async function decodeVideoSample(sample, { timeoutMs = 5000 } = {}) {
  if (!Buffer.isBuffer(sample) || sample.length === 0) {
    return { attempted: false, outcome: 'unsupported', framesDecoded: 0 };
  }
  const input = Buffer.from(sample.subarray(0, MAX_SAMPLE_BYTES));
  const timeout = Number.isFinite(timeoutMs) && timeoutMs > 0
    ? Math.min(5000, Math.max(1, Math.floor(timeoutMs))) : 5000;
  return new Promise(resolve => {
    let child, timer, finished = false, progress = Buffer.alloc(0);
    const result = (outcome, frames = 0, attempted = true) => ({
      attempted, outcome, framesDecoded: outcome === 'decoded' ? Math.min(1, frames) : 0,
    });
    const finish = value => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      resolve(value);
    };
    const stop = outcome => {
      if (finished) return;
      finish(result(outcome));
      try { child.kill('SIGKILL'); } catch (_) { /* no process errors in evidence */ }
      try { child.stdin.destroy(); } catch (_) { /* bounded shutdown */ }
      try { child.stdout.destroy(); } catch (_) { /* bounded shutdown */ }
      try { child.unref(); } catch (_) { /* do not wait on uncooperative children */ }
    };
    try {
      child = childProcess.spawn('ffmpeg', [
        '-hide_banner', '-loglevel', 'error', '-nostats', '-nostdin',
        '-protocol_whitelist', 'pipe', '-i', 'pipe:0',
        '-map', '0:v:0', '-frames:v', '1', '-progress', 'pipe:1', '-f', 'null', '-',
      ], {
        shell: false, windowsHide: true,
        stdio: ['pipe', 'pipe', 'ignore'],
        env: { PATH: process.env.PATH || '/usr/bin:/bin' },
      });
    } catch (_) {
      finish(result('unavailable', 0, false));
      return;
    }
    child.once('error', () => finish(result('unavailable', 0, false)));
    child.once('close', code => {
      if (finished) return;
      const frames = [...progress.toString('ascii').matchAll(/^frame=\s*(\d{1,9})\s*$/gm)]
        .some(match => Number(match[1]) >= 1) ? 1 : 0;
      finish(result(code === 0 && frames === 1 ? 'decoded' : 'failed', frames));
    });
    child.stdout.on('data', chunk => {
      if (finished) return;
      const data = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk);
      if (progress.length + data.length > MAX_PROGRESS_BYTES) {
        stop('failed');
        return;
      }
      progress = Buffer.concat([progress, data]);
    });
    child.stdout.on('error', () => stop('failed'));
    // FFmpeg may stop after its first frame before all prefix bytes are sent.
    // EPIPE is expected there; only its exit/progress determine the result.
    child.stdin.on('error', () => {});
    timer = setTimeout(() => stop('timeout'), timeout);
    try { child.stdin.end(input); } catch (_) { stop('failed'); }
  });
}

// Bounded non-fragmented, unencrypted H.264/AAC MP4 sample reconstruction.
// This changes only chunk offsets in a complete observed moov box. All media
// payload bytes are copied from the original prefix, with no synthesized gaps.
const MAX_SAMPLE = 1024 * 1024;
const MAX_MOOV = 256 * 1024;
function rangeOf(r) {
  const m = /^bytes (\d+)-(\d+)\/(\d+)$/.exec(String(r?.contentRange || ''));
  if (!m || r.status !== 206 || !Buffer.isBuffer(r.body)) return null;
  const [start,end,total] = m.slice(1).map(Number);
  if (![start,end,total].every(Number.isSafeInteger) || start < 0 || end < start || end >= total || end-start+1 !== r.body.length) return null;
  if (r.contentEncoding && String(r.contentEncoding).toLowerCase() !== 'identity') return null;
  if (!/^"[^"\r\n]{1,256}"$/.test(String(r.etag || '')) || !r.finalUrl) return null;
  return {start,end,total};
}
function boxAt(b,p,limit) {
  if (p+8 > b.length || p+8 > limit) return null;
  let size=b.readUInt32BE(p),header=8;
  const type=b.toString('ascii',p+4,p+8);
  if (size===1) {
    if(p+16>b.length || p+16>limit)return null;
    const n=b.readBigUInt64BE(p+8);if(n>BigInt(Number.MAX_SAFE_INTEGER))return null;
    size=Number(n);header=16;
  }
  if(size<header || size>limit-p || !/^[\x20-\x7e]{4}$/.test(type))return null;
  return {start:p,end:p+size,payload:p+header,type};
}
function planMp4Tail(head) {
  const r=rangeOf(head),b=head?.body;
  if(!r||r.start!==0||b.length>MAX_SAMPLE||r.total<=b.length)return null;
  let p=0;
  for(let i=0;i<16;i++){
    const box=boxAt(b,p,r.total);if(!box)return null;
    if(i===0&&box.type!=='ftyp')return null;
    if(box.type==='mdat'){
      const length=r.total-box.end;
      if(box.payload>=b.length||box.end<=b.length||length<8||length>MAX_MOOV||r.total>Number.MAX_SAFE_INTEGER-length)return null;
      return {start:box.end,end:r.total-1,total:r.total,mdatStart:box.start,mdatPayload:box.payload};
    }
    if(!['ftyp','free','skip','wide'].includes(box.type)||box.end>b.length)return null;
    p=box.end;
  }
  return null;
}
function buildMp4Prefix(head,tail) {
  const p=planMp4Tail(head),r=rangeOf(tail);
  if(!p||!r||r.start!==p.start||r.end!==p.end||r.total!==p.total||head.etag!==tail.etag||head.finalUrl!==tail.finalUrl)return null;
  const moov=Buffer.from(tail.body),top=boxAt(moov,0,moov.length);
  if(!top||top.type!=='moov'||top.end!==moov.length)return null;
  let boxes=0,tracks=0,visibleChunk=false;
  function entries(box){
    const off=box.payload;if(off+8>box.end||moov.readUInt32BE(off)!==0)return false;
    let cursor=off+8,count=moov.readUInt32BE(off+4);
    if(count<1||count>16)return false;
    while(count--){const entry=boxAt(moov,cursor,box.end);if(!entry||!['avc1','avc3','mp4a'].includes(entry.type))return false;cursor=entry.end;}
    return cursor===box.end;
  }
  function walk(start,end,level,track){
    let cursor=start;
    while(cursor<end){
      if(++boxes>4096)return false;
      const box=boxAt(moov,cursor,end);if(!box)return false;
      if(['mvex','cmov','pssh','senc','saio','saiz','sinf'].includes(box.type))return false;
      if(level===0&&box.type==='trak'){
        const t={tables:0,descriptions:0};tracks++;
        if(!walk(box.payload,box.end,1,t)||t.tables!==1||t.descriptions!==1)return false;
      }else if((level===1&&box.type==='mdia')||(level===2&&box.type==='minf')||(level===3&&box.type==='stbl')){
        if(!walk(box.payload,box.end,level+1,track))return false;
      }else if(level===4&&box.type==='stsd'){
        if(!entries(box))return false;track.descriptions++;
      }else if(level===4&&(box.type==='stco'||box.type==='co64')){
        const off=box.payload,width=box.type==='stco'?4:8;
        if(off+8>box.end||moov.readUInt32BE(off)!==0)return false;
        const count=moov.readUInt32BE(off+4);
        if(!count||off+8+count*width!==box.end)return false;
        for(let i=0;i<count;i++){
          const at=off+8+i*width,value=width===4?BigInt(moov.readUInt32BE(at)):moov.readBigUInt64BE(at);
          if(value<BigInt(p.mdatPayload)||value>=BigInt(p.start))return false;
          const adjusted=value+BigInt(moov.length);
          if(adjusted>BigInt(Number.MAX_SAFE_INTEGER)||(width===4&&adjusted>0xffffffffn))return false;
          if(adjusted<BigInt(Math.min(MAX_SAMPLE,head.body.length+moov.length)))visibleChunk=true;
          if(width===4)moov.writeUInt32BE(Number(adjusted),at);else moov.writeBigUInt64BE(adjusted,at);
        }
        track.tables++;
      }
      cursor=box.end;
    }
    return cursor===end;
  }
  if(!walk(top.payload,top.end,0,null)||!tracks||!visibleChunk)return null;
  return Buffer.concat([head.body.subarray(0,p.mdatStart),moov,head.body.subarray(p.mdatStart)]).subarray(0,MAX_SAMPLE);
}
module.exports = { decodeVideoSample, planMp4Tail, buildMp4Prefix };
