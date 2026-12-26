"""Public stock UI popup family gate; native monitor PCM and four controls."""
import hashlib,io,json,os,struct,time,wave,subprocess as sp,shutil
from zipfile import ZipFile
from pathlib import Path
import numpy as np
from PIL import Image
import yaml
import native_av_wall as av
import native_tactical_ab as ab
R,E=av.ROOT,av.EVIDENCE
NEW=R/"build/signal-frontier-source.zip"; OLD=R/"incumbent/build/signal-frontier-source.zip"
RATE=22050; CAT="data/SF_ORIGINAL/SOUND/SAMPLE.CAT"
sha=lambda b:hashlib.sha256(b).hexdigest()
need=av.require
result={"status":"NOT_QUALIFIED","candidate":av.sha(NEW),"incumbent":av.sha(OLD),"stock":av.sha(av.STOCK),"arms":{}}
def save():
    (E/"popup-result.json").write_text(json.dumps(result,indent=2))
    print("POPUP_RESULT",json.dumps(result),flush=True)

def parse(b):
    n=struct.unpack_from("<I",b)[0]//8; end=n*8; a=[]
    for i in range(n):
        pos,l=struct.unpack_from("<II",b,8*i)
        need(pos==end and b[pos]==0,"invalid CAT offset/name")
        a.append(b[pos+1:pos+1+l]);end=pos+1+l
    need(end==len(b),"CAT tail")
    return a
def pcm(b):
    with wave.open(io.BytesIO(b)) as w:
        need((w.getnchannels(),w.getsampwidth(),w.getframerate())==(1,2,RATE),"bad WAV")
        return np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(float)

def refs():
    need(result["candidate"]=="ec663649f18a66378741f88e1e1072c22b7b29ee8453c5dbc1d5ac06d000c139","wrong previously qualified candidate archive")
    need(result["incumbent"]=="851a9d6ac9c7792c9b96f982b9786bcef5715c7d19fcff66561e643343e42282","wrong incumbent archive")
    need(result["stock"]=="d39ad766c9c2054caa9a1a65e294d1ac93fb2a6de577a5dbe3e938cb66c60038","wrong stock")
    with ZipFile(OLD) as a,ZipFile(NEW) as b:
        need(len(a.namelist())==135 and a.namelist()==b.namelist(),"archive structure changed")
        delta=[p for p in a.namelist() if a.read(p)!=b.read(p)]
        need(delta==[CAT],"archive delta not exactly GEO CAT")
        old,new=parse(a.read(CAT)),parse(b.read(CAT))
        need(len(old)==len(new)==14,"GEO count changed")
        need([i for i in range(14) if old[i]!=new[i]]==[1,2,3],"not exactly popup family")
        battle=parse(b.read("data/SF_ORIGINAL/SOUND/SAMPLE2.CAT"))
        need(len(battle)==42 and sha(battle[40])=="94eb4b60b618a2d531516d9b89024a8e452fa968de20c139038f785a21a5d9b5" and sha(battle[41])=="e9bea588930caaa7c2786f193bf22a3426626d1140e419f9341819cd02749155","battle identity")
        references={f"geo-{i}":pcm(w) for i,w in enumerate(new) if i not in (1,2,3)}
        assets={}
        for prefix,entries in [("old",old),("new",new)]:
            for i in (1,2,3):
                w=entries[i];x=pcm(w);label=f"{prefix}-{i}"
                references[label]=x
                (E/(label+".wav")).write_bytes(w)
                peak=float(np.max(np.abs(x)));rms=float(np.sqrt(np.mean(x*x)))
                need(100<peak<=6000 and x[0]==x[-1]==0,"popup levels/endpoints")
                assets[label]={"sha256":sha(w),"seconds":len(x)/RATE,"peak":peak,"rms":rms}
        rec={"members":135,"changed":delta,"geoChanged":[1,2,3],"geoUnchanged":11,"battleUnchanged":42,"assets":assets}
        (E/"popup-archive-delta.json").write_text(json.dumps(rec,indent=2));result["archive"]=rec
    return references

def match(raw,ref):
    ref=ref-ref.mean();n=len(ref);m=len(raw);N=1<<(m+n-2).bit_length()
    y=np.fft.irfft(np.fft.rfft(raw,N)*np.fft.rfft(ref[::-1],N),N)[n-1:m]
    c=np.r_[0,np.cumsum(raw)];d=np.r_[0,np.cumsum(raw*raw)]
    energy=d[n:]-d[:-n]-(c[n:]-c[:-n])**2/n
    scores=np.where(energy>n*15**2,y/np.sqrt(np.maximum(energy,1)*np.dot(ref,ref)),0.)
    j=int(np.argmax(scores))
    return {"correlation":float(scores[j]),"seconds":j/RATE,"gain":float(y[j]/np.dot(ref,ref))}

original=av.profile;ui=0
def profile(label,music,saved=None):
    p,s,argv=original(label,music,saved); cfg=p/"config/options.cfg"
    old=cfg.read_text();need(old.count("  soundVolume: 0")==1 and "  uiVolume:" not in old,"profile schema")
    cfg.write_text(old.replace("  soundVolume: 0",f"  soundVolume: 0\n  uiVolume: {ui}"))
    v=yaml.safe_load(cfg.read_text())["options"]
    need((v["musicVolume"],v["soundVolume"],v["uiVolume"])==(0,0,ui),"incorrect volume overrides")
    shutil.copyfile(cfg,E/(label+"-options-before.cfg"))
    return p,s,argv
av.profile=profile

def pixels(label):
    return np.asarray(Image.open(E/(label+".png")).convert("RGB")).astype(int)
def dist(a,b):return float(np.mean(np.any(a!=b,axis=2)))
def capture(s,label,action):
    out=E/(label+".pcm");av.capture(label+"-before")
    with out.open("wb") as fd:
        proc=sp.Popen(["parec","--device=oxce_avqa.monitor","--raw","--format=s16le","--rate=22050","--channels=1"],stdout=fd)
        try:
            time.sleep(.85);s.healthy()
            if action:av.click(288,5)
            else:time.sleep(1.13)
            av.capture(label+"-after");time.sleep(.8);s.healthy()
        finally:proc.terminate();proc.wait(timeout=5)
    b=out.read_bytes();need(len(b)>=RATE*2*2 and len(b)%2==0,"short PCM")
    with wave.open(str(E/(label+".wav")),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE);w.writeframes(b)
    return np.frombuffer(b,dtype="<i2").astype(float)

def arm(name,package,seed,ui_value,action,repeat,references,expected):
    global ui
    ui=ui_value;rec={"uiVolume":ui,"musicVolume":0,"soundVolume":0,"cases":[],"pass":False};result["arms"][name]=rec
    s=ab.Session(name,package,0,seed)
    try:
        s.start(saved=True)
        av.command("key","F5");s.wait(lambda:s.quick.is_file() and s.quick.stat().st_size>0,"strategic cold F5 absent",7)
        time.sleep(.3);q=E/(name+"-initial.sav");shutil.copyfile(s.quick,q)
        h0,b0=list(yaml.safe_load_all(seed.read_bytes()));h,b=list(yaml.safe_load_all(q.read_bytes()))
        need(h["version"]==h0["version"] and h["mods"]==h0["mods"] and not b.get("battleGame"),"wrong stock save")
        ident=lambda v:[(x.get("name"),x.get("lon"),x.get("lat")) for x in v["bases"]]
        need(ident(b)==ident(b0),"base identity changed");rec["base"]=ident(b);time.sleep(.8)
        for i in range(repeat):
            label=f"{name}-{i}";x=capture(s,label,action)
            a,b=pixels(label+"-before"),pixels(label+"-after")
            crop=lambda z:z[84:302,12:628,:]
            change=dist(crop(a),crop(b))
            metrics={k:match(x,r) for k,r in references.items()}
            family={k:v for k,v in metrics.items() if k.startswith(("old-","new-"))}
            winner=max(family,key=lambda k:family[k]["correlation"])
            rivals=[v["correlation"] for k,v in family.items() if k!=winner]
            m=family[winner]
            cell={"label":label,"peak":float(np.max(np.abs(x))),"samples":len(x),"centerChanged":change,"winner":winner,"winnerMatch":m,"maxRival":max(rivals),"allMatches":metrics}
            if action:
                # The full horizontal popup masks the globe; Escape returns to the
                # native geoscape. The geometry witnesses accompany retained PNGs.
                av.command("key","Escape");time.sleep(1);av.capture(label+"-return")
                back=dist(crop(a),crop(pixels(label+"-return")))
                cell["returnDifference"]=back
                cell["visualPass"]=change>.35 and back<.12
            else:cell["visualPass"]=change<.12
            if expected:
                cell["audioPass"]=winner.startswith(expected+"-") and m["correlation"]>.90 and m["gain"]>.025 and m["correlation"]>max(rivals)+.06 and .4<m["seconds"]<2.1
            else:
                cell["audioPass"]=cell["peak"]==0 and max(v["correlation"] for v in family.values())<.4
            cell["pass"]=cell["visualPass"] and cell["audioPass"] and cell["peak"]<32767
            rec["cases"].append(cell);save()
        rec["pass"]=all(c["pass"] for c in rec["cases"]) and len(rec["cases"])==repeat;save()
    except Exception as e:
        rec["error"]=str(e);av.capture(name+"-failure");save()
    finally:s.stop()

def main():
    references=refs()
    seed=R/"prior-strategic/av-evidence/strategic-fresh-active.sav"
    need(av.sha(seed)=="e985fc9b14d0d81ccf3ef9da18ba6a692c0ed0b822f3861cd85ebad83360274c","wrong seed")
    result["seed"]=av.sha(seed)
    for config in [("candidate-active",NEW,80,True,12,"new"),("candidate-muted",NEW,0,True,2,None),("candidate-idle",NEW,80,False,2,None),("incumbent-active",OLD,80,True,3,"old")]:
        n,p,u,a,k,e=config;arm(n,p,seed,u,a,k,references,e)
    result["observedNewVariants"]=sorted({c["winner"] for c in result["arms"]["candidate-active"]["cases"] if c.get("pass")})
    ok=len(result["arms"])==4 and all(v["pass"] for v in result["arms"].values()) and result["observedNewVariants"]==["new-1","new-2","new-3"]
    result["status"]="PASS_ALL_THREE_NATIVE_WINDOW_POPUP_VARIANTS" if ok else "NOT_QUALIFIED"
    save();need(ok,"native popup controls failed")
if __name__=="__main__":
    try:main()
    finally:save()
