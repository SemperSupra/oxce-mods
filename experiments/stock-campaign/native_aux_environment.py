"""Public stock fresh terrain binding, sample identity and mute controls."""
import copy, hashlib, json, os, re, shutil, struct, time, wave
from pathlib import Path
from zipfile import ZipFile
import numpy as np
import yaml
import native_av_wall as av
import native_tactical_ab as ab

R,E=av.ROOT,av.EVIDENCE
OLD=R/"integrated/build/signal-frontier-source.zip"
NEW=R/"build/signal-frontier-source.zip"
ACTIVE=R/"fixture-active.zip"
UNBOUND=R/"fixture-unbound.zip"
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
    cat="data/SF_ORIGINAL/SOUND/SAMPLE2.CAT"
    rule="user/mods/signal-frontier/Ruleset/35-tactical.rul"
    require(av.sha(OLD)=="851a9d6ac9c7792c9b96f982b9786bcef5715c7d19fcff66561e643343e42282","wrong incumbent")
    with ZipFile(OLD) as old,ZipFile(NEW) as new:
        require(old.namelist()==new.namelist() and len(old.namelist())==135,"unexpected member delta")
        diffs=[n for n in old.namelist() if old.read(n)!=new.read(n)]
        require(diffs==[cat],"unexpected asset delta "+str(diffs))
        prev,nxt=parsecat(old.read(cat)),parsecat(new.read(cat))
        require(len(prev)==42 and len(nxt)==43 and prev==nxt[:42],"legacy CAT entry changed")
        require(sha(prev[41])=="e9bea588930caaa7c2786f193bf22a3426626d1140e419f9341819cd02749155","wrong original relay")
        refs={}
        for i in [41,42]:
            p=E/f"cue-{i}.wav";p.write_bytes(nxt[i]);refs[i]=samples(p)
        ref=refs[42];peak=float(np.max(np.abs(ref)));rms=float(np.sqrt(np.mean(ref**2)))
        require(len(ref)==132300 and 80<rms<3500 and peak<8000,"asset profile")
        require(abs(ref[0]-ref[-1])<1200,"loop seam")
        text=new.read(rule).decode()
        doc=yaml.safe_load(text)
        require(len(doc["terrains"])==1 and doc["terrains"][0]["name"]=="SF_RELAY","unexpected product terrain")
        needle="mapScripts:"
        require(text.count(needle)==1 and text.count("    type: STR_SF_RELAY\n    terrains: [SF_RELAY]")==1,"unexpected stock selection")
        fixture="""  - name: SF_RELAY_AUX_AUDIO
    ambience: 42
    ambientVolume: 0.65
    mapDataSets: [SFROOM]
    mapBlocks:
      - name: SF_ROOM10
        width: 10
        length: 10
"""
        active=text.replace(needle,fixture+needle).replace("    type: STR_SF_RELAY\n    terrains: [SF_RELAY]","    type: STR_SF_RELAY\n    terrains: [SF_RELAY_AUX_AUDIO]")
        unbound=active.replace("    ambience: 42\n    ambientVolume: 0.65\n","")
        expect=yaml.safe_load(text)
        expect["terrains"].append(dict(expect["terrains"][0],name="SF_RELAY_AUX_AUDIO",ambience=42))
        next(t for t in expect["alienDeployments"] if t["type"]=="STR_SF_RELAY")["terrains"]=["SF_RELAY_AUX_AUDIO"]
        require(yaml.safe_load(active)==expect,"unexpected fixture rule semantics")
        for p,t in [(ACTIVE,active),(UNBOUND,unbound)]:
            with ZipFile(p,"w") as out:
                for n in new.infolist():out.writestr(copy.copy(n),t.encode() if n.filename==rule else new.read(n.filename))
            with ZipFile(p) as out:
                require(out.namelist()==new.namelist() and [n for n in out.namelist() if out.read(n)!=new.read(n)]==[rule],"fixture changed additional bytes")
        result["delta"]={"members":len(old.namelist()),"changed":diffs,"unchangedExistingBattleSamples":42,"newIndex":42,"candidateRuleUnchanged":True,"fixtureRule":rule,"fixtureTerrain":"SF_RELAY_AUX_AUDIO","fixtureOnly":True,"activeFixture":av.sha(ACTIVE),"unboundFixture":av.sha(UNBOUND),"ruleActiveHash":sha(active.encode()),"ruleUnboundHash":sha(unbound.encode()),"reference":sha(nxt[42]),"rms":rms,"peak":peak,"seam":float(abs(ref[0]-ref[-1]))}
        checkpoint();return refs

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

def cell(label,package,sound,expected,terrain,refs):
    global SOUND
    SOUND=sound; s=ab.Session(label,package,0)
    try:
        # Ordinary fresh New Battle UI route from pinned native harness.
        s.start(saved=False)
        b=s.f5(label+"-initial")
        require(b.get("missionType")=="STR_SF_RELAY" and b.get("depth")==0 and any(terrain in row for row in b["flattenedMapTerrainNames"]),"wrong native terrain")
        require(b.get("ambience")==expected,"native terrain ambience field mismatch "+str(b.get("ambience")))
        if expected in (41,42): require(abs(b.get("ambientVolume")-.65)<1e-6,"native ambient gain mismatch")
        # No buttons/movement during the quiet capture; wait for any click SFX.
        time.sleep(2); av.capture(label+"-quiet-before"); s.record_pcm(label,15);av.capture(label+"-quiet-after")
        obs=samples(E/(label+".wav"))
        peak=float(np.max(np.abs(obs)))
        rec={"nativeAmbience":b.get("ambience"),"nativeAmbientVolume":b.get("ambientVolume"),"terrain":b["flattenedMapTerrainNames"],"samples":len(obs),"peak":peak,"rms":float(np.sqrt(np.mean(obs**2))),"save":av.sha(s.last),"pcm":av.sha(E/(label+".pcm"))}
        if sound and expected in (41,42):
            windows=[]
            ref=refs[expected];wrong=refs[83-expected]
            for sec in [1,2,3,4,5,6,7,8,9,10,11,12]:
                at=sec*22050
                q=obs[at:at+4096]
                require(len(q)==4096 and np.std(q)>15,"no ambient signal "+str(sec))
                coeff,offset=match(ref,q);wrongCoeff,_=match(wrong,q);windows.append({"seconds":sec,"correlation":coeff,"wrongCorrelation":wrongCoeff,"refOffset":offset})
            rec["windows"]=windows
            rec["minCorrelation"]=min(w["correlation"] for w in windows)
            rec["maxWrongCorrelation"]=max(w["wrongCorrelation"] for w in windows)
            rec["minIdentityGap"]=min(w["correlation"]-w["wrongCorrelation"] for w in windows)
            # Verify phase advances with time across two six-second repeats.
            advance=[((w["refOffset"]-windows[0]["refOffset"]-(w["seconds"]-1)*22050+len(ref)//2)%len(ref))-len(ref)//2 for w in windows]
            rec["maxPhaseErrorSamples"]=max(abs(x) for x in advance)
            rec["pass"]=rec["minCorrelation"]>.93 and rec["minIdentityGap"]>.15 and rec["maxPhaseErrorSamples"]<250 and peak<32767
        else: rec["pass"]=peak==0 and len(obs)>22050*13
        result["cases"][label]=rec;checkpoint()
        require(rec["pass"],"identity, repeat or silent control failed "+label)
    finally:s.stop()

try:
    refs=inspect_delta()
    errors={}
    for label,package,sound,expected,terrain in [("fixture-active",ACTIVE,100,42,"SF_RELAY_AUX_AUDIO"),("fixture-muted",ACTIVE,0,42,"SF_RELAY_AUX_AUDIO"),("fixture-unbound",UNBOUND,100,-1,"SF_RELAY_AUX_AUDIO"),("incumbent-relay",OLD,100,41,"SF_RELAY")]:
        try: cell(label,package,sound,expected,terrain,refs)
        except Exception as e: errors[label]=str(e);result["errors"]=errors;checkpoint()
    require(not errors and len(result["cases"])==4 and all(c["pass"] for c in result["cases"].values()),"incomplete native environmental matrix")
    result["state"]="PASS_STOCK_SECOND_TERRAIN_FIXTURE_ONLY"
except Exception as e:
    result["error"]=str(e);raise
finally:checkpoint()
