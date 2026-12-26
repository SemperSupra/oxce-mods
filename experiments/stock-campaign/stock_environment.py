"""Public stock fresh terrain binding, sample identity and mute controls."""
import hashlib, json, os, re, shutil, struct, time, wave
from pathlib import Path
from zipfile import ZipFile
import numpy as np
import yaml
import native_av_wall as av
import native_tactical_ab as ab

R,E=av.ROOT,av.EVIDENCE
OLD=R/"baseline-build/signal-frontier-source.zip"
NEW=R/"build/signal-frontier-source.zip"
def require(t,x): av.require(t,x)
def sha(b): return hashlib.sha256(b).hexdigest()
result={"state":"NOT_QUALIFIED","stock":av.sha(av.STOCK),"baseline":av.sha(OLD),"candidate":av.sha(NEW),"cases":{}}
def checkpoint():
    (E/"environment-result.json").write_text(json.dumps(result,indent=2))
    print("ENVIRONMENT_RESULT",json.dumps(result),flush=True)

def parsecat(b):
    n=struct.unpack_from("<I",b)[0]//8
    require(n>0 and n*8<len(b),"bad CAT index")
    out=[]
    for i in range(n):
        pos,size=struct.unpack_from("<II",b,i*8)
        require(b[pos]==0 and b[pos+1:pos+5]==b"RIFF","invalid CAT entry")
        out.append(b[pos+1:pos+1+size])
    return out

def samples(p):
    with wave.open(str(p),"rb") as f:
        require(f.getsampwidth()==2 and f.getnchannels()==1 and f.getframerate()==22050,"wrong PCM format")
        return np.frombuffer(f.readframes(f.getnframes()),dtype="<i2").astype(float)

def match(ref, x):
    # Reference is periodic, test against every possible starting phase.
    x=x-x.mean(); n=len(x); tiled=np.r_[ref,ref[:n-1]]
    m=len(tiled); length=1<<(m+n-2).bit_length()
    vals=np.fft.irfft(np.fft.rfft(tiled,length)*np.fft.rfft(x[::-1],length),length)[n-1:m]
    c=np.r_[0,np.cumsum(tiled)]; d=np.r_[0,np.cumsum(tiled**2)]
    den=np.sqrt(np.clip(d[n:]-d[:-n]-(c[n:]-c[:-n])**2/n,1e-10,None)*np.sum(x**2))
    j=int(np.argmax(vals/den))
    return float((vals/den)[j]),j

def inspect_delta():
    with ZipFile(OLD) as old,ZipFile(NEW) as new:
        require(old.namelist()==new.namelist() and len(old.namelist())==135,"unexpected member delta")
        diffs=[n for n in old.namelist() if old.read(n)!=new.read(n)]
        cat="data/SF_ORIGINAL/SOUND/SAMPLE2.CAT"
        require(len(diffs)==2 and cat in diffs,"unexpected asset delta "+str(diffs))
        rule=next(n for n in diffs if n!=cat)
        require(rule.endswith(".rul"),"missing terrain ruleset")
        before=[x for x in yaml.safe_load_all(old.read(rule))]
        after=[x for x in yaml.safe_load_all(new.read(rule))]
        terrains=[t for d in after if isinstance(d,dict) for t in (d.get("terrains") or []) if t.get("name")=="SF_RELAY"]
        require(len(terrains)==1,"terrain not unique")
        require(terrains[0].pop("ambience")==40 and terrains[0].pop("ambientVolume")==.65,"bad binding")
        require(before==after,"non-environment rules changed")
        prev, nxt=parsecat(old.read(cat)),parsecat(new.read(cat))
        require(len(prev)==40 and len(nxt)==41 and prev==nxt[:40],"legacy CAT entry changed")
        p=E/"relay-environment-reference.wav"; p.write_bytes(nxt[-1]); ref=samples(p)
        peak=float(np.max(np.abs(ref))); rms=float(np.sqrt(np.mean(ref**2)))
        require(len(ref)==132300 and 80<rms<3500 and peak<8000,"asset profile")
        require(abs(ref[0]-ref[-1])<1200,"loop seam")
        result["delta"]={"members":len(old.namelist()),"changed":diffs,"unchangedExistingBattleSamples":40,"newIndex":40,"terrain":"SF_RELAY","ambientVolume":.65,"reference":av.sha(p),"rms":rms,"peak":peak,"seam":float(abs(ref[0]-ref[-1]))}
        checkpoint();return ref

# Alter only options before the native process starts, not save or runtime.
# Existing av.profile sets SFX=0 for score qualification; set it here explicitly.
original_profile=av.profile
SOUND=0
def profile(label, volume, saved=None):
    p,saves,argv=original_profile(label,0,saved)
    f=p/"config/options.cfg"
    f.write_text(f.read_text().replace("soundVolume: 0",f"soundVolume: {SOUND}\n  uiVolume: 0"))
    return p,saves,argv
av.profile=profile

def cell(label,package,sound,expected,ref):
    global SOUND
    SOUND=sound; s=ab.Session(label,package,0)
    try:
        # Ordinary fresh New Battle UI route from pinned native harness.
        s.start(saved=False)
        b=s.f5(label+"-initial")
        require(b.get("missionType")=="STR_SF_RELAY" and b.get("depth")==0 and any("SF_RELAY" in row for row in b["flattenedMapTerrainNames"]),"wrong native terrain")
        require(b.get("ambience")==expected,"native terrain ambience field mismatch "+str(b.get("ambience")))
        if expected==40: require(abs(b.get("ambientVolume")-.65)<1e-6,"native ambient gain mismatch")
        # No buttons/movement during the quiet capture; wait for any click SFX.
        time.sleep(2); av.capture(label+"-quiet-before"); s.record_pcm(label,15);av.capture(label+"-quiet-after")
        obs=samples(E/(label+".wav"))
        peak=float(np.max(np.abs(obs)))
        rec={"nativeAmbience":b.get("ambience"),"nativeAmbientVolume":b.get("ambientVolume"),"terrain":b["flattenedMapTerrainNames"],"samples":len(obs),"peak":peak,"rms":float(np.sqrt(np.mean(obs**2))),"save":av.sha(s.last),"pcm":av.sha(E/(label+".pcm"))}
        if sound and expected==40:
            windows=[]
            for sec in [1,2,3,4,5,6,7,8,9,10,11,12]:
                at=sec*22050
                q=obs[at:at+4096]
                require(len(q)==4096 and np.std(q)>15,"no ambient signal "+str(sec))
                coeff,offset=match(ref,q);windows.append({"seconds":sec,"correlation":coeff,"refOffset":offset})
            rec["windows"]=windows
            rec["minCorrelation"]=min(w["correlation"] for w in windows)
            # Verify phase advances with time across two six-second repeats.
            advance=[((w["refOffset"]-windows[0]["refOffset"]-(w["seconds"]-1)*22050+len(ref)//2)%len(ref))-len(ref)//2 for w in windows]
            rec["maxPhaseErrorSamples"]=max(abs(x) for x in advance)
            rec["pass"]=rec["minCorrelation"]>.93 and rec["maxPhaseErrorSamples"]<250 and peak<32767
        else: rec["pass"]=peak==0 and len(obs)>22050*13
        result["cases"][label]=rec;checkpoint()
        require(rec["pass"],"identity, repeat or silent control failed "+label)
    finally:s.stop()

try:
    ref=inspect_delta()
    errors={}
    for label,package,sound,expected in [("candidate-loop",NEW,100,40),("candidate-muted",NEW,0,40),("baseline-no-binding",OLD,100,-1)]:
        try: cell(label,package,sound,expected,ref)
        except Exception as e: errors[label]=str(e);result["errors"]=errors;checkpoint()
    require(not errors and len(result["cases"])==3 and all(c["pass"] for c in result["cases"].values()),"incomplete native environmental matrix")
    result["state"]="PASS_STOCK_SF_RELAY_LOOP_AND_CONTROLS"
except Exception as e:
    result["error"]=str(e);raise
finally:checkpoint()
