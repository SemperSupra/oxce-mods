"""Public native OXCE composition source gate: exact artifacts, native seed, four volume controls."""
import hashlib, io, json, os, struct, time, wave, subprocess as sp
from pathlib import Path
from zipfile import ZipFile
import numpy as np
import native_av_wall as av
import native_tactical_ab as ab

R,E=av.ROOT,av.EVIDENCE
NEW=R/"build/signal-frontier-source.zip"
RATE=22050
PACKAGE=json.loads((E/"refined-composition-result.json").read_text())["candidate"]
STOCK="d39ad766c9c2054caa9a1a65e294d1ac93fb2a6de577a5dbe3e938cb66c60038"
sha=lambda b:hashlib.sha256(b).hexdigest()
def need(x,msg):av.require(x,msg)
def pcm(b):
    with wave.open(io.BytesIO(b)) as w:
        need((w.getnchannels(),w.getsampwidth(),w.getframerate())==(1,2,RATE),"wrong PCM format")
        return np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(float)
result={"status":"NOT_QUALIFIED","candidate":av.sha(NEW),"stock":av.sha(av.STOCK),"arms":{}}
def save():
    (E/"mix-result.json").write_text(json.dumps(result,indent=2))
    print("MIX_RESULT",json.dumps(result),flush=True)

def refs():
    need(result["candidate"]==PACKAGE and result["stock"]==STOCK,"package or stock pin mismatch")
    with ZipFile(NEW) as z:
        b=z.read("data/SF_ORIGINAL/SOUND/SAMPLE2.CAT")
        n=struct.unpack_from("<I",b)[0]//8;need(n==42,"CAT member count")
        out={}
        for i in [40,41]:
            p,l=struct.unpack_from("<II",b,8*i)
            w=b[p+1:p+1+l];need(b[p]==0 and w[:4]==b"RIFF","CAT index invalid")
            expected={40:"94eb4b60b618a2d531516d9b89024a8e452fa968de20c139038f785a21a5d9b5",41:"e9bea588930caaa7c2786f193bf22a3426626d1140e419f9341819cd02749155"}[i]
            need(sha(w)==expected,"CAT payload differs")
            (E/f"cue-{i}.wav").write_bytes(w);out[i]=pcm(w)
        music={}
        for k in ["gmgeo1","gminter","gmtactic1","gmenbase"]:
            w=z.read("data/SF_ORIGINAL/SOUND/"+k+".wav")
            (E/(k+"-reference.wav")).write_bytes(w);music[k]=pcm(w)
        need(sha((E/"gmtactic1-reference.wav").read_bytes())=="fb5827dd55fcff03387951fabfc3f93aefd862a05cd1fc748e27bc144dd4f13c","refined score changed")
        return music,out[40],out[41]

# Normalized, zero-mean matched filter over every phase in the circular source.
def phase(ref,x):
    x=x-x.mean();n=len(x);m=len(ref);d=np.resize(ref,m+n-1)
    if np.dot(x,x)<1:return 0.,0
    N=1<<(len(d)+n-2).bit_length()
    y=np.fft.irfft(np.fft.rfft(d,N)*np.fft.rfft(x[::-1],N),N)[n-1:len(d)]
    cs=np.r_[0,np.cumsum(d)];sq=np.r_[0,np.cumsum(d*d)]
    energy=sq[n:]-sq[:-n]-(cs[n:]-cs[:-n])**2/n
    scores=y/np.sqrt(np.maximum(energy,1)*np.dot(x,x))
    j=int(np.argmax(scores))
    return float(scores[j]),j

def aligned(ref,offset,n):
    return ref[(np.arange(n)+offset)%len(ref)]

def coeff(x,cols):
    # Stable least-squares on centered waveform columns.
    A=np.column_stack([v-v.mean() for v in cols])
    q=x-x.mean()
    c=np.linalg.lstsq(A,q,rcond=None)[0]
    return c, A@c

def corr(a,b):
    a=a-a.mean();b=b-b.mean()
    denom=np.linalg.norm(a)*np.linalg.norm(b)
    return float(np.dot(a,b)/denom) if denom>0 else 0.

def pulse_match(raw,ref):
    ref=ref-ref.mean();n=len(ref);m=len(raw);N=1<<(m+n-2).bit_length()
    y=np.fft.irfft(np.fft.rfft(raw,N)*np.fft.rfft(ref[::-1],N),N)[n-1:m]
    c=np.r_[0,np.cumsum(raw)];d=np.r_[0,np.cumsum(raw*raw)]
    energy=d[n:]-d[:-n]-(c[n:]-c[:-n])**2/n
    # Require >= 15 PCM RMS-over-full-event and positive fit.
    ok=energy>n*15**2
    scores=np.where(ok,y/np.sqrt(np.maximum(energy,1)*np.dot(ref,ref)),0.)
    j=int(np.argmax(scores));scale=float(y[j]/np.dot(ref,ref))
    return {"correlation":float(scores[j]),"sample":j,"seconds":j/RATE,"gain":scale}

def model(x,music,amb,enable_music,enable_amb,pulse):
    # Fit phases ONLY on pre-action quiet 1..5.5 s, then challenge held-out
    # post-action 10..14 s and the event interval without phase re-selection.
    a,b=RATE, int(5.5*RATE);c,d=10*RATE,14*RATE
    need(len(x)>=d,"insufficient capture")
    quiet=x[a:b]
    refs=[music["gmtactic1"],amb]; enabled=[enable_music,enable_amb]
    offsets=[None,None]; cfs=[0.,0.]; residual=quiet-quiet.mean()
    for _ in range(2):
        for i,r in enumerate(refs):
            if not enabled[i]:continue
            if offsets[i] is not None:
                residual+=cfs[i]*(aligned(r,offsets[i],len(quiet))-aligned(r,offsets[i],len(quiet)).mean())
            _,offsets[i]=phase(r,residual)
            v=aligned(r,offsets[i],len(quiet));v=v-v.mean()
            cfs[i]=float(np.dot(residual,v)/np.dot(v,v));residual-=cfs[i]*v
    indices=[i for i in range(2) if enabled[i]]
    gain=[0.,0.]; hold_gain=[0.,0.]; partial=[0.,0.]; hold_partial=[0.,0.]
    if indices:
        full=[aligned(refs[i],offsets[i]-a,len(x)) for i in indices]
        qcols=[v[a:b] for v in full];hcols=[v[c:d] for v in full]
        qcoef,qfit=coeff(quiet,qcols);hcoef,hfit=coeff(x[c:d],hcols)
        prediction=np.zeros(len(x))
        for j,i in enumerate(indices):
            gain[i]=float(qcoef[j]);hold_gain[i]=float(hcoef[j]);prediction+=qcoef[j]*full[j]
            qp=quiet-qfit+qcoef[j]*(qcols[j]-qcols[j].mean())
            hp=x[c:d]-hfit+hcoef[j]*(hcols[j]-hcols[j].mean())
            partial[i]=corr(qp,qcols[j]);hold_partial[i]=corr(hp,hcols[j])
        residual=x-prediction
        quiet_r=corr(quiet,qfit);hold_r=corr(x[c:d],hfit)
    else:
        residual=x;quiet_r=hold_r=0.
    # Measure pulse on residual held-out event interval (6..10 seconds).
    p=pulse_match(residual[6*RATE:10*RATE],pulse);p["absolute_seconds"]=p["seconds"]+6
    # Competing score roles estimated on signal minus the ambient term.
    role_refs={}
    if enable_music:
        y=quiet.copy()
        if enable_amb:
            y-=gain[1]*aligned(amb,offsets[1],len(quiet))
        for k,v in music.items():role_refs[k]=phase(v,y)[0]
    # Check inactive controls by correlated gain (not just a broad raw peak).
    inactive={}
    for i,k in enumerate(["music","ambience"]):
        if not enabled[i] and np.max(np.abs(residual[a:b]))>0:
            z=residual[a:b];co,off=phase(refs[i],z);v=aligned(refs[i],off,len(z));v=v-v.mean()
            inactive[k]={"correlation":co,"gain":float(np.dot(z-z.mean(),v)/np.dot(v,v))}
    return {"offsets_pre":offsets,"gain_pre":gain,"gain_holdout":hold_gain,"component_correlation_pre":partial,"component_correlation_holdout":hold_partial,"mix_correlation_pre":quiet_r,"mix_correlation_holdout":hold_r,"pulse_residual":p,"role_correlations":role_refs,"inactive_residual":inactive,"peak":float(np.max(np.abs(x))),"clipped":int(np.sum(np.abs(x)>=32767)),"samples":len(x)}

# Only stock options changed per arm.
sound_volume=0
original_profile=av.profile
def profile(label,music_volume,saved):
    p,saves,argv=original_profile(label,music_volume,saved)
    cfg=p/"config/options.cfg";cfg.write_text(cfg.read_text().replace("  soundVolume: 0",f"  soundVolume: {sound_volume}\n  uiVolume: 0"))
    return p,saves,argv
av.profile=profile

def state(b):
    unit=ab.selected(b)
    weap=[i for i in b["items"] if i.get("owner")==unit["id"] and i["type"]=="STR_SF_SURVEY_TOOL" and i.get("inventoryslot")=="STR_RIGHT_HAND"]
    need(len(weap)==1,"no selected survey tool")
    ammo=[i for i in b["items"] if i["id"]==weap[0]["ammoItem"]];need(len(ammo)==1,"no loaded cell")
    need(b.get("missionType")=="STR_SF_RELAY" and b.get("depth")==0 and b.get("ambience")==41 and abs(b.get("ambientVolume")-.65)<1e-6 and any("SF_RELAY" in row for row in b["flattenedMapTerrainNames"]),"wrong native ambience or terrain")
    return {"selected":unit["id"],"position":list(ab.pos(unit)),"tu":unit["tu"],"turn":b["turn"],"ammo":ammo[0]["ammoqty"],"weapon":weap[0]["id"],"ambience":b["ambience"],"ambientVolume":b["ambientVolume"]}

def choose(b):
    a=ab.pos(ab.selected(b));t=ab.tile_map(b);occ={ab.pos(u) for u in b["units"]}
    for v in ab.adjacent(a):
        if ab.empty(t,v,occ) and ab.edge(t,a,v)[0]<0:return v
    raise RuntimeError("no open adjacent test tile")

def capture(s,label,act):
    raw=E/(label+".pcm")
    with raw.open("wb") as file:
        proc=sp.Popen(["parec","--device=oxce_avqa.monitor","--raw","--format=s16le","--rate=22050","--channels=1"],stdout=file)
        try:
            time.sleep(7);s.healthy();act();s.healthy();time.sleep(8)
        finally:proc.terminate();proc.wait(timeout=5)
    b=raw.read_bytes();need(len(b)%2==0 and len(b)>=RATE*2*15,"short native capture")
    with wave.open(str(E/(label+".wav")),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE);w.writeframes(b)
    return np.frombuffer(b,dtype="<i2").astype(float)

def arm(label,seed,anchor,target,mv,sv,music,pulse,amb):
    global sound_volume
    sound_volume=sv;rec={"music_volume":mv,"sound_volume":sv};result["arms"][label]=rec
    s=ab.Session(label,NEW,mv,seed)
    try:
        s.start(saved=True);b=s.f5(label+"-before")
        rec["before"]=state(b);need(rec["before"]==anchor,"same-save state differs")
        need(choose(b)==target,"same-save target differs")
        av.command("key","Home");time.sleep(.4)
        a=ab.pos(ab.selected(b));x,y=ab.project(a,target);need(ab.inverse(a,x,y)==tuple(target),"projection mismatch")
        rec["target"]=list(target);rec["screen"]=[x,y]
        av.command("key","e");time.sleep(.8);av.capture(label+"-action-menu")
        av.command("key","2");time.sleep(.8);av.capture(label+"-targeting")
        obs=capture(s,label+"-mix",lambda:av.click(x,y));av.capture(label+"-fired")
        q=s.f5(label+"-after");rec["after"]=state(q)
        A,B=rec["before"],rec["after"]
        rec["action_pass"]=all(A[k]==B[k] for k in ("selected","position","turn","weapon","ambience","ambientVolume")) and A["ammo"]==B["ammo"]+1 and A["tu"]>B["tu"]
        m=model(obs,music,amb,bool(mv),bool(sv),pulse);rec["audio"]=m
        # Both constituent phases learned before event must explain holdout after event,
        # each independently correlated after subtracting the other. Volume controls
        # identify muted layers and residual shot; exact digital silence for full mute.
        if mv or sv:
            component=all(m["gain_pre"][i]>.025 and m["gain_holdout"][i]>.025 and m["component_correlation_pre"][i]>.90 and m["component_correlation_holdout"][i]>.90 and abs(m["gain_pre"][i]-m["gain_holdout"][i])<.08 for i,v in enumerate([mv,sv]) if v)
            rec["component_pass"]=component and m["mix_correlation_pre"]>.96 and m["mix_correlation_holdout"]>.96
            rec["pulse_pass"]=(m["pulse_residual"]["correlation"]>.82 and m["pulse_residual"]["gain"]>.025) if sv else (m["pulse_residual"]["correlation"]<.4)
            rec["inactive_pass"]=all(abs(v["gain"])<.025 for v in m["inactive_residual"].values())
            role=m["role_correlations"]
            rec["role_pass"]=not mv or (role["gmtactic1"]>.96 and role["gmtactic1"]>max(v for k,v in role.items() if k!="gmtactic1")+.01)
        else:
            rec["component_pass"]=rec["pulse_pass"]=rec["inactive_pass"]=rec["role_pass"]=(m["peak"]==0)
        rec["pass"]=all(rec[k] for k in ("action_pass","component_pass","pulse_pass","inactive_pass","role_pass")) and m["clipped"]==0
        save()
    except Exception as e:
        rec["error"]=str(e);av.capture(label+"-failure");save()
    finally:s.stop()

def main():
    global sound_volume
    music,pulse,amb=refs()
    # Actual fresh stock New Battle (not a fabricated seed).
    sound_volume=0;s=ab.Session("fresh-seed",NEW,0)
    try:
        s.start(saved=False);b=s.f5("fresh-seed");seed=s.last
        anchor=state(b);target=choose(b)
        result["fresh_seed"]={"sha256":av.sha(seed),"state":anchor,"target":list(target)};save()
    finally:s.stop()
    for label,mv,sv in [("combined",80,80),("music-only",80,0),("effects-only",0,80),("mute",0,0)]:
        arm(label,seed,anchor,target,mv,sv,music,pulse,amb)
    cells=list(result["arms"].values())
    same=len(cells)==4 and all(c.get("pass") for c in cells) and all(c["before"]==cells[0]["before"] and c["after"]==cells[0]["after"] and c["target"]==cells[0]["target"] for c in cells)
    result["status"]="PASS_NATIVE_COMBINED_STOCK_MIX" if same else "NOT_QUALIFIED_MIX"
    result["transition"]="NOT_RUN"
    save();need(same,"native integrated volume matrix failed")

if __name__=="__main__":
    try:main()
    finally:save()
