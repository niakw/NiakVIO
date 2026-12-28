#!/usr/bin/env python3
"""Shared ES5 media dimension probe for provider/lego JavaScript wrappers.

The probe reads bounded media prefix bytes (MPEG-TS H.264/HEVC SPS or MP4
tkhd) and returns the real display height. It is intentionally pure ES5 so it
runs in QuickJS/TV, Android WebView and Node tests without native helpers.
"""
from __future__ import annotations

MEDIA_HEIGHT_JS = r'''
function _mhU16(b,i){return (b[i]<<8)|b[i+1]}
function _mhU32(b,i){return ((b[i]<<24)|(b[i+1]<<16)|(b[i+2]<<8)|b[i+3])>>>0}
function _mhRbsp(src){
  var out=[];
  for(var i=0;i<src.length;i++){
    if(i+2<src.length&&src[i]===0&&src[i+1]===0&&src[i+2]===3){out.push(0,0);i+=2}
    else out.push(src[i]);
  }
  return out;
}
function _mhBits(arr){
  var pos=0;
  return {
    u:function(n){
      var v=0;
      for(var i=0;i<n;i++){
        var byte=arr[pos>>3];
        var bit=byte==null?0:(byte>>(7-(pos&7)))&1;
        v=(v<<1)|bit;pos++;
      }
      return v>>>0;
    },
    ue:function(){
      var z=0;
      while(this.u(1)===0&&z<32)z++;
      if(z===0)return 0;
      if(z>=32)return 0;
      return ((1<<z)-1)+this.u(z);
    },
    se:function(){var v=this.ue();return (v&1)?-((v+1)>>1):(v>>1)},
    skip:function(n){pos+=n}
  };
}
function _mhH264Height(nal){
  try{
    var rb=_mhBits(_mhRbsp(nal));
    var profile=rb.u(8);rb.u(8);rb.u(8);rb.ue();
    var chroma=1;
    var high=[100,110,122,244,44,83,86,118,128,138,139,134,135];
    if(high.indexOf(profile)>=0){
      chroma=rb.ue();
      if(chroma===3)rb.u(1);
      rb.ue();rb.ue();rb.u(1);
      if(rb.u(1)){
        var cnt=chroma!==3?8:12;
        for(var i=0;i<cnt;i++){
          if(rb.u(1)){
            var last=8,next=8,sz=(i<6?16:64);
            for(var j=0;j<sz;j++){
              if(next!==0)next=(last+rb.se()+256)%256;
              last=next!==0?next:last;
            }
          }
        }
      }
    }
    rb.ue();
    var poc=rb.ue();
    if(poc===0)rb.ue();
    else if(poc===1){
      rb.u(1);rb.se();rb.se();
      var n=rb.ue();
      for(var k=0;k<n;k++)rb.se();
    }
    rb.ue();rb.u(1);
    var wMbs=rb.ue()+1,hMap=rb.ue()+1;
    var frameMbsOnly=rb.u(1);
    if(!frameMbsOnly)rb.u(1);
    rb.u(1);
    var cropL=0,cropR=0,cropT=0,cropB=0;
    if(rb.u(1)){cropL=rb.ue();cropR=rb.ue();cropT=rb.ue();cropB=rb.ue()}
    var subW=chroma===3?1:(chroma===0?1:2);
    var subH=chroma===1?2:(chroma===3?1:2);
    var width=wMbs*16-(cropL+cropR)*subW;
    var height=(2-frameMbsOnly)*hMap*16-(cropT+cropB)*subH;
    if(width>0&&height>0)return {width:width,height:height};
  }catch(_e){}
  return null;
}
function _mhHevcHeight(nal){
  try{
    var rb=_mhBits(_mhRbsp(nal));
    rb.u(4);
    var maxSub=rb.u(3);
    rb.u(1);
    rb.u(2);rb.u(1);rb.u(5);rb.u(32);rb.u(4);rb.u(44);rb.u(8);
    var prof=[],lvl=[];
    for(var i=0;i<maxSub;i++){prof.push(rb.u(1));lvl.push(rb.u(1))}
    if(maxSub>0)for(var j=maxSub;j<8;j++)rb.u(2);
    for(var k=0;k<maxSub;k++){
      if(prof[k])rb.skip(88);
      if(lvl[k])rb.u(8);
    }
    rb.ue();
    var chroma=rb.ue();
    if(chroma===3)rb.u(1);
    var width=rb.ue(),height=rb.ue();
    var cropL=0,cropR=0,cropT=0,cropB=0;
    if(rb.u(1)){cropL=rb.ue();cropR=rb.ue();cropT=rb.ue();cropB=rb.ue()}
    var subW=chroma===3?1:(chroma===2?2:2);
    var subH=chroma===1?2:(chroma===3?1:2);
    width-=cropL*subW+cropR*subW;
    height-=cropT*subH+cropB*subH;
    if(width>0&&height>0)return {width:width,height:height};
  }catch(_e){}
  return null;
}
function _mhMp4Height(b){
  try{
    function boxes(start,end,depth){
      var out=[],p=start;
      while(p+8<=end&&out.length<256){
        var size=_mhU32(b,p),type=String.fromCharCode(b[p+4],b[p+5],b[p+6],b[p+7]),hdr=8;
        if(size===1){size=_mhU32(b,p+8)*4294967296+_mhU32(b,p+12);hdr=16}
        else if(size===0)size=end-p;
        if(size<8)break;
        if(p+size>end){out.push({type:type,payload:p+hdr,end:end});break}
        out.push({type:type,payload:p+hdr,end:p+size});
        p+=size;
        if(depth>4)break;
      }
      return out;
    }
    var moov=null,top=boxes(0,b.length,0);
    for(var m=0;m<top.length;m++)if(top[m].type==="moov"){moov=top[m];break}
    if(!moov)return null;
    var traks=boxes(moov.payload,moov.end,1);
    for(var ti=0;ti<traks.length;ti++){
      if(traks[ti].type!=="trak")continue;
      var kids=boxes(traks[ti].payload,traks[ti].end,2);
      for(var ki=0;ki<kids.length;ki++){
        if(kids[ki].type!=="tkhd")continue;
        var ver=b[kids[ki].payload];
        var off=kids[ki].payload+4+(ver===1?16:8)+4+4+(ver===1?8:4)+8+2+2+2+2+36;
        if(off+8<=kids[ki].end){
          var w=_mhU32(b,off)>>>16,h=_mhU32(b,off+4)>>>16;
          if(w>0&&h>0)return {width:w,height:h,source:"mp4"};
        }
      }
    }
  }catch(_e){}
  return null;
}
function probeMediaDimensions(bytes){
  if(!bytes||!bytes.length)return {width:0,height:0,source:"",video:false,image:false};
  var b=bytes instanceof Uint8Array?bytes:new Uint8Array(bytes);
  if(b.length>=3&&b[0]===0xff&&b[1]===0xd8&&b[2]===0xff)return {width:0,height:0,source:"jpeg",video:false,image:true};
  if(b.length>=8&&b[0]===0x89&&b[1]===0x50&&b[2]===0x4e&&b[3]===0x47)return {width:0,height:0,source:"png",video:false,image:true};
  if(b.length>=6&&b[0]===0x47&&b[1]===0x49&&b[2]===0x46)return {width:0,height:0,source:"gif",video:false,image:true};
  var tsStart=-1;
  for(var i=0;i<Math.min(b.length,2048);i++){
    if(b[i]===0x47&&(i+188>=b.length||b[i+188]===0x47)){tsStart=i;break}
  }
  if(tsStart>=0){
    var pmtPid=-1,videoPid=-1,streamType=0;
    for(var off=tsStart;off+188<=b.length;off+=188){
      if(b[off]!==0x47)continue;
      var pusi=(b[off+1]&0x40)!==0,pid=((b[off+1]&0x1f)<<8)|b[off+2],afc=(b[off+3]>>4)&3;
      var p=off+4;
      if(afc===2)continue;
      if(afc===3){var al=b[p];p+=1+al}
      if(p>=off+188||!pusi)continue;
      if(pid===0&&pmtPid<0){
        var ptr=b[p],q0=p+1+ptr;
        if(q0+8<off+188&&b[q0]===0){
          var len=_mhU16(b,q0+1)&0xfff;
          for(var r=q0+8;r+4<=q0+3+len&&r<off+188;r+=4){
            var prog=_mhU16(b,r),mp=_mhU16(b,r+2)&0x1fff;
            if(prog!==0&&mp>0&&mp<0x1fff){pmtPid=mp;break}
          }
        }
      }
      if(pid===pmtPid&&pmtPid>=0){
        var ptr2=b[p],q=p+1+ptr2;
        if(q+12<off+188&&b[q]===2){
          var secLen=_mhU16(b,q+1)&0xfff,infoLen=_mhU16(b,q+10)&0xfff;
          var rr=q+12+infoLen,end=Math.min(q+3+secLen,off+188);
          while(rr+5<=end){
            var st=b[rr],epid=_mhU16(b,rr+1)&0x1fff,esLen=_mhU16(b,rr+3)&0xfff;
            if(st===0x1b||st===0x24||st===0x02){videoPid=epid;streamType=st;break}
            rr+=5+esLen;
          }
        }
      }
    }
    if(videoPid>=0){
      var es=[];
      for(var off2=tsStart;off2+188<=b.length&&es.length<900000;off2+=188){
        if(b[off2]!==0x47)continue;
        var pusi2=(b[off2+1]&0x40)!==0,pid2=((b[off2+1]&0x1f)<<8)|b[off2+2],afc2=(b[off2+3]>>4)&3;
        if(pid2!==videoPid||afc2===2)continue;
        var p2=off2+4;
        if(afc2===3){var al2=b[p2];p2+=1+al2}
        if(p2>=off2+188)continue;
        if(pusi2&&p2+9<=off2+188&&b[p2]===0&&b[p2+1]===0&&b[p2+2]===1){
          var hdrLen=b[p2+8];p2+=9+hdrLen;
        }
        if(p2>=off2+188)continue;
        for(var ei=p2;ei<off2+188;ei++)es.push(b[ei]);
      }
      var esb=new Uint8Array(es),idx=0;
      while(idx+4<esb.length){
        if(esb[idx]===0&&esb[idx+1]===0&&esb[idx+2]===1){
          var j=idx+3,k=j+1;
          while(k+3<esb.length&&!(esb[k]===0&&esb[k+1]===0&&(esb[k+2]===1||(esb[k+2]===0&&esb[k+3]===1))))k++;
          var endN=k;
          while(endN>j&&esb[endN-1]===0)endN--;
          var dims=null;
          if(streamType===0x1b&&(esb[j]&0x1f)===7)dims=_mhH264Height(esb.subarray(j+1,endN));
          else if(streamType===0x24&&((esb[j]>>1)&0x3f)===33)dims=_mhHevcHeight(esb.subarray(j+2,endN));
          if(dims&&dims.width>0&&dims.height>0)return {width:dims.width,height:dims.height,source:streamType===0x1b?"ts-h264":"ts-hevc",video:true,image:false,ts:true};
          idx=k;
        }else idx++;
      }
    }
    return {width:0,height:0,source:"ts",video:true,image:false,ts:true};
  }
  if(b.length>=12){
    var brand=String.fromCharCode(b[4],b[5],b[6],b[7]);
    if(brand==="ftyp"||brand==="styp"||brand==="moov"){
      var mp4=_mhMp4Height(b);
      return {width:mp4&&mp4.width||0,height:mp4&&mp4.height||0,source:mp4?mp4.source:"mp4",video:true,image:false};
    }
  }
  if(b.length>=4&&(b[0]===0x1a&&b[1]===0x45&&b[2]===0xdf&&b[3]===0xa3))return {width:0,height:0,source:"webm",video:true,image:false};
  if(b.length>=4&&(b[0]===0x49&&b[1]===0x44&&b[2]===0x33))return {width:0,height:0,source:"id3",video:false,image:false};
  return {width:0,height:0,source:"",video:false,image:false};
}
function mediaQualityFromHeight(height){
  var h=Number(height||0);
  if(h>=4000)return "4320p";
  if(h>=2000)return "2160p";
  if(h>=1350)return "1440p";
  if(h>=900)return "1080p";
  if(h>=650)return "720p";
  if(h>=550)return "576p";
  if(h>=450)return "480p";
  if(h>=330)return "360p";
  if(h>=220)return "240p";
  return "";
}
'''
