"""Public stock transition rep of exact composed source; no package or save edits."""
from pathlib import Path
from zipfile import ZipFile
from PIL import Image
import hashlib, json, os, struct, time, wave
import numpy as np
import native_av_wall as av
import native_tactical_ab as ab
R,E=av.ROOT,av.EVIDENCE
NEW=R/"build/signal-frontier-source.zip"
PKG="541bd9e83c6cf22c3b5f2f8d3893b7e623643fe47ce35cecca3e0c864135620b"
STOCK="d39ad766c9c2054caa9a1a65e294d1ac93fb2a6de577a5dbe3e938cb66c60038"
LOOP="e9bea588930caaa7c2786f193bf22a3426626d1140e419f9341819cd02749155"
result={"status":"NOT_QUALIFIED","stock":av.sha(av.STOCK),"candidate":av.sha(NEW),"cases":{}}
def checkpoint():
    (E/"transition-result.json").write_text(json.dumps(result,indent=2))
    print("TRANSITION_RESULT",json.dumps(result),flush=True)
def require(t,x): av.require(t,x)
def wav(path):
    with wave.open(str(path),"rb") as f:
        require((f.getnchannels(),f.getsampwidth(),f.getframerate())==(1,2,22050),"unexpected WAV format")
        return np.frombuffer(f.readframes(f.getnframes()),dtype="<i2").astype(float)
def match(ref,x):
    x=x-x.mean(); n=len(x); tiled=np.r_[ref,ref[:n-1]]
    m=len(tiled)
    leng=1<<(m+n-2).bit_length()
    vals=np.fft.irfft(np.fft.rfft(tiled,leng)*np.fft.rfft(x[::-1],leng),leng)[n-1:m]
    c=np.r_[0,np.cumsum(tiled)];d=np.r_[0,np.cumsum(tiled*tiled)]
    var=np.clip(d[n:]-d[:-n]-(c[n:]-c[:-n])**2/n,1e-10,None)
    scale=np.sqrt(var*np.sum(x*x))
    if not np.any(scale):return 0.,0
    j=int(np.argmax(vals/scale))
    return float((vals/scale)[j]),j
def assess(label,s,ref,expect):
    # No buttons during these captures. Identical sample count requirements and no sound level changes.
    s.record_pcm(label,7)
    a=wav(E/(label+".wav"));peak=float(np.max(np.abs(a)))
    require((E/(label+".pcm")).read_bytes()==a.astype("<i2").tobytes(),"WAV and raw mismatch")
    rec={"samples":len(a),"peak":peak,"rms":float(np.sqrt(np.mean(a*a))),"pcmSHA":av.sha(E/(label+".pcm"))}
    if expect:
        wins=[]
        for sec in (1,2,3,4,5):
            n=int(sec*22050);x=a[n:n+4096]
            c,j=match(ref,x);wins.append({"sec":sec,"correlation":c,"lag":j})
        advance=[(w["lag"]-wins[0]["lag"]-(w["sec"]-1)*22050+len(ref)//2)%len(ref)-len(ref)//2 for w in wins]
        rec.update(windows=wins,minCorrelation=min(w["correlation"] for w in wins),maxPhaseError=max(abs(x) for x in advance))
        rec["pass"]=rec["minCorrelation"]>.93 and rec["maxPhaseError"]<250 and 0<peak<32767
    else:
        rec["pass"]=peak==0 and len(a)>=5*22050
    result["cases"][label]=rec;checkpoint()
    require(rec["pass"],"identity/cessation gate failed "+label)
def stats(b):
    return {"missionType":b.get("missionType"),"depth":b.get("depth"),"ambience":b.get("ambience"),"ambientVolume":b.get("ambientVolume"),"terrain":b.get("flattenedMapTerrainNames"),"selected":ab.stats(b)}
def change(s1,s2):
    a=np.asarray(Image.open(E/(s1+".png")).convert("RGB"),dtype=np.int16)
    b=np.asarray(Image.open(E/(s2+".png")).convert("RGB"),dtype=np.int16)
    return float(np.mean(np.max(np.abs(a-b),axis=2)>12))
orig=av.profile
def profile(label, volume, saved=None):
    p,s,argv=orig(label,0,saved)
    cfg=p/"config/options.cfg"
    old=cfg.read_text();require(old.count("soundVolume: 0")==1,"profile source sound unexpectedly different")
    cfg.write_text(old.replace("soundVolume: 0","soundVolume: 100\n  uiVolume: 0"))
    return p,s,argv
av.profile=profile
s=None
try:
    require(result["candidate"]==PKG and result["stock"]==STOCK,"exact package/runtime mismatch")
    with ZipFile(NEW) as z:
        cat=z.read("data/SF_ORIGINAL/SOUND/SAMPLE2.CAT")
        require(struct.unpack_from("<I",cat)[0]//8==42,"catalog count")
        p,n=struct.unpack_from("<II",cat,41*8)
        f=E/"relay-environment-reference.wav";f.write_bytes(cat[p+1:p+1+n]); require(av.sha(f)==LOOP,"reference identity")
    ref=wav(f)
    s=ab.Session("transition",NEW,0)
    s.start(); b=s.f5("before-abort"); data=stats(b)
    require(data["missionType"]=="STR_SF_RELAY" and data["depth"]==0 and data["ambience"]==41 and abs(data["ambientVolume"]-.65)<1e-5 and any("SF_RELAY" in row for row in data["terrain"]),"unexpected native terrain binding")
    result["nativeBefore"]=data;result["nativeBeforeSHA"]=av.sha(s.last); checkpoint()
    time.sleep(2);av.capture("before-abort-quiet");assess("pre-abort-loop",s,ref,True)
    # Pinned BattlescapeState 158–159: abort button at logical x+240,y+16;
    # previously witnessed end turn x255, y152 gives abort x255, y168.
    av.click(255,168);av.capture("abort-dialog-cancel")
    # Pinned AbortMissionState button positions: cancel 184,110,120x16; OK 16,110,120x16.
    av.click(235,118);time.sleep(1.0);av.capture("after-cancel-battle")
    b2=s.f5("after-cancel"); data2=stats(b2)
    result["nativeAfterCancel"]=data2;result["nativeAfterCancelSHA"]=av.sha(s.last)
    require(data==data2,"cancel did not preserve tactical state")
    time.sleep(2);assess("after-cancel-loop",s,ref,True)
    av.click(255,168);av.capture("abort-dialog-confirm")
    av.click(75,118);time.sleep(4);s.healthy();av.capture("after-abort")
    assess("post-abort-quiet",s,ref,False);av.capture("after-abort-quiet")
    result["screenTransitionFraction"]=change("after-cancel-battle","after-abort")
    result["dialogFraction"]=change("before-abort-quiet","abort-dialog-cancel")
    require(result["screenTransitionFraction"]>.20 and result["dialogFraction"]>.10,"weak screenshot change, require visual transition")
    s.healthy()
    result["status"]="PASS_STOCK_AUDIO_TRANSITION_PENDING_INDEPENDENT_SCREEN_REVIEW"
except Exception as e:
    result["error"]=str(e)
    try:av.capture("transition-failure")
    except Exception:pass
    raise
finally:
    if s is not None:s.stop()
    checkpoint()
