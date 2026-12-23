"""Independent native stock evidence for disjoint previously public source cells.
The case is selected via CELL; record partial evidence on every exit.
"""
import json, os, time, subprocess as sp, wave, hashlib
from pathlib import Path
from zipfile import ZipFile
from PIL import Image, ImageChops
import native_av_wall as av
import native_tactical_ab as ab
from native_tactical_followon import tactical, stats, tile_map, edge
R,E=av.ROOT,av.EVIDENCE
CELL=os.environ["CELL"]
OLD=R/"baseline-build/signal-frontier-source.zip"; NEW=R/"build/signal-frontier-source.zip"
result={"cell":CELL,"stock":av.sha(av.STOCK),"old":av.sha(OLD),"new":av.sha(NEW),"status":"NOT_QUALIFIED"}
def need(test,why): av.require(test,why)
def wall():
    ready=R/"wall-seed/av-evidence/interior-candidate-before.sav"
    original=R/"prior-native/av-evidence/prepare-start.sav"
    need(av.sha(ready)=="0b9e83538bafd5ed4c7ac2e78964f6a0efebdbc76eedbbf4b5915be8c68058ce","wrong verified wall seed")
    need(av.sha(original)=="4cfae34c856a59e850c7b88ab9231cfedec8df52e21d933aea840c8e5165d125","wrong original seed")
    anchor=tactical(ready); target=(3,10,0)
    need(stats(anchor)["position"]==(3,11,0) and stats(anchor)["tu"]==12 and edge(tile_map(anchor),(3,11,0),target)==(17,0),"wrong wall control")
    for label,package in (("old-wall",OLD),("new-wall",NEW)):
        result[label]=ab.test_arm(label,package,ready,anchor,target,4,False)
    o,n=result["old-wall"],result["new-wall"]
    need(tuple(o["after"]["position"])==target and o["after"]["tu"]==4,"negative control did not cross")
    need(n["after"]["position"][1]>=11 and tuple(n["after"]["position"])!=target and n["after"]["tu"]<12,"candidate direct wall crossing not prevented")
    result["wall"]="PASS_DIRECT_TARGET_DIFFERENTIAL"
    # Retain exact same original native door fixture; use candidate alone.
    ab.CANDIDATE=NEW
    result["door"]=ab.door_trial(original)
    need(result["door"]["traversed"] and result["door"]["tile_change"],"door traversal/state not confirmed")
    result["status"]="PASS_WALL_AND_ONE_DOOR_ONLY_AI_PATH_NOT_RUN"
def capture_state(label):
    av.capture(label)
    return av.sha(E/(label+".png"))
def crop_sha(name,box):
    im=Image.open(E/(name+".png")).convert("RGB")
    return hashlib.sha256(im.crop(tuple(x*2 for x in box)).tobytes()).hexdigest()
def palette():
    result["arms"]={}
    for label,package in (("old",OLD),("new",NEW)):
        av.CONTENT=package
        p,saves,argv=av.profile("controls-"+label,0)
        log=p/"user/openxcom.log"
        states={}
        with (E/(label+"-console.txt")).open("w") as con:
            proc=sp.Popen(argv,cwd=p,env=dict(os.environ,SDL_AUDIODRIVER="dummy"),stdout=con,stderr=sp.STDOUT)
            def snap(name): states[name]=capture_state(label+"-"+name)
            def move(x,y):av.command("mousemove",2*x+1,2*y+1);time.sleep(.35)
            try:
                end=time.monotonic()+25
                while time.monotonic()<end:
                    need(proc.poll() is None,"stock terminated")
                    if log.exists() and "OpenXcom started successfully!" in log.read_text(errors="replace"):break
                    time.sleep(.2)
                else:raise RuntimeError("stock startup absent")
                time.sleep(1.25);av.command("key","Escape");time.sleep(1.6);move(5,5);snap("menu")
                av.click(210,100);move(5,5);snap("setup")
                move(304,34);snap("hover")
                av.command("mousedown",1);time.sleep(.35);snap("pressed")
                av.command("mouseup",1);time.sleep(.8);snap("mission-open")
                av.click(188,58);move(5,5);snap("mission-selected")
                av.click(304,34);snap("mission-reopened");av.click(188,49);move(5,5);snap("mission-restored")
                av.click(111,101);move(5,5);snap("slider-changed")
                av.click(288,101);snap("difficulty-open");av.click(239,120);move(5,5);snap("difficulty-selected")
                av.command("key","Tab");time.sleep(.4);snap("tab-focus")
                av.click(160,184);move(5,5);snap("cancel-return")
                need(proc.poll() is None and "[FATAL]" not in log.read_text(errors="replace") and "[ERROR]" not in log.read_text(errors="replace"),"stock engine error")
                result["arms"][label]={"screens":states,"mission_text_changed":crop_sha(label+"-setup",(99,27,296,42))!=crop_sha(label+"-mission-selected",(99,27,296,42)),
                    "mission_restored_equal":crop_sha(label+"-setup",(99,27,296,42))==crop_sha(label+"-mission-restored",(99,27,296,42)),
                    "slider_pixels_changed":crop_sha(label+"-mission-restored",(20,89,145,112))!=crop_sha(label+"-slider-changed",(20,89,145,112)),
                    "difficulty_pixels_changed":crop_sha(label+"-slider-changed",(178,94,296,109))!=crop_sha(label+"-difficulty-selected",(178,94,296,109)),
                    "tab_focus_visual_change":states["tab-focus"]!=states["difficulty-selected"],
                    "cancel_menu_equal":states["cancel-return"]==states["menu"]}
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:proc.wait(timeout=4)
                    except sp.TimeoutExpired:proc.kill();proc.wait()
                if log.exists():(E/(label+"-engine.log")).write_bytes(log.read_bytes())
                result.setdefault("partial_states",{})[label]=states
    # Report machine witnesses separately from visual interpretation.
    for a in result["arms"].values():
        need(a["mission_text_changed"] and a["slider_pixels_changed"] and a["cancel_menu_equal"],"input pixel witnesses incomplete")
    result["status"]="OBSERVED_CONTROLS_NEEDS_VISUAL_REVIEW"
def audio():
    import numpy as np
    # Stock audio output plus candidate and baseline original track bytes.
    for label,pack in (("old",OLD),("new",NEW)):
        with ZipFile(pack) as z:
            names=[n for n in z.namelist() if n.lower().endswith("/gmtactic1.wav")]
            need(len(names)==1,"missing unique original tactical track")
            (E/(label+"-reference.wav")).write_bytes(z.read(names[0]))
    original=R/"prior-native/av-evidence/prepare-start.sav"
    need(av.sha(original)=="4cfae34c856a59e850c7b88ab9231cfedec8df52e21d933aea840c8e5165d125","wrong audio seed")
    for label,volume in (("active",80),("muted",0)):
        s=ab.Session("audio-"+label,NEW,volume,original)
        try:
            s.start(saved=True);q=s.f5("audio-"+label+"-initial")
            s.record_pcm("audio-"+label,10 if volume else 7)
        finally:s.stop()
    def wave_samples(p):
        with wave.open(str(p),"rb") as w:
            need(w.getsampwidth()==2,"unexpected format")
            rate,channels=w.getframerate(),w.getnchannels()
            a=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(float).reshape(-1,channels).mean(axis=1)
        if rate!=22050:
            a=np.interp(np.arange(int(len(a)*22050/rate))*rate/22050,np.arange(len(a)),a)
        return a
    def correlate(reference,observed):
        observed=observed-observed.mean();n=len(observed); m=len(reference)
        L=1 << (m+n-2).bit_length()
        x=np.fft.irfft(np.fft.rfft(reference,L)*np.fft.rfft(observed[::-1],L),L)[n-1:m]
        c=np.r_[0,np.cumsum(reference)];d=np.r_[0,np.cumsum(reference**2)]
        sums=c[n:]-c[:-n];energy=d[n:]-d[:-n]-sums*sums/n
        denom=np.sqrt(np.clip(energy,1e-8,None)*np.sum(observed**2))
        return float(np.max(x/denom))
    raw=wave_samples(E/"audio-active.wav");mute=wave_samples(E/"audio-muted.wav")
    baseline=wave_samples(E/"old-reference.wav");candidate=wave_samples(E/"new-reference.wav")
    windows=[]
    for i in range(10):
        pos=int((1+i*.55)*22050);x=raw[pos:pos+4096]
        need(len(x)==4096 and np.std(x)>20,"insufficient active window")
        windows.append({"offset":pos,"candidate":correlate(candidate,x),"baseline":correlate(baseline,x)})
    result["windows"]=windows;result["mute_peak"]=float(np.max(np.abs(mute)));result["active_peak"]=float(np.max(np.abs(raw)))
    need(result["mute_peak"]==0 and result["active_peak"]>100 and result["active_peak"]<32767,"PCM/mute invalid")
    need(min(w["candidate"] for w in windows)>.98,"candidate identity not demonstrated")
    need(sum(w["candidate"]>w["baseline"]+.01 for w in windows)>=8,"candidate not distinguished from baseline")
    result["status"]="PASS_NATIVE_TRACK_IDENTITY_AND_MUTE_HUMAN_LISTENING_NOT_RUN"
try:
    {"wall":wall,"palette":palette,"av":audio}[CELL]()
except Exception as exc:
    result["error"]=str(exc)
    raise
finally:
    (E/"source-cell-result.json").write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2),flush=True)
