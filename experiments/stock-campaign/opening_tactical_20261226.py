"""Genuine native in-transit continuation: screenshot-gated landing, tactical entry, bounded extraction/debrief."""
import json, os, shutil, subprocess as sp, time
from pathlib import Path
from zipfile import ZipFile
from PIL import Image, ImageOps
import yaml
from reload import ROOT, STOCK, sha, check, capture, command, click
from verify_campaign import inspect, progress

EXPECTED_GAME="164e0f1a22df57b39e4e6163629887dbbdf2fdc109ada91d7e0d4abca6110187"
EXPECTED_SEED="c59a0101bfff752b156d9ffd137424d6cf8c94616161b0759e373010404dcf0b"
EXPECTED_LANDING="5455fd5a9c22320fcdd04a5449d4c4cea1214b804b47ae9a67ad5b0cc841ced3"
def unique(root,name):
    a=list(root.rglob(name)); check(len(a)==1,"missing/ambiguous "+name); return a[0]
def read(raw):
    h,s=yaml.safe_load_all(raw)
    check(h["version"]=="Extended 8.6.5" and h["mods"]==["signal-frontier ver: 0.1.0"],"wrong stock or original master")
    return h,s
def transit(s):
    b,=s["bases"]; c,=b["crafts"]; m,=[x for x in s["missionSites"] if x.get("id")==1]
    d=c.get("dest") or {}
    check(not s.get("battleGame") and c["type"]=="STR_SF_RESPONDER" and c["id"]==1,"wrong live responder")
    check(d.get("type")=="STR_TERROR_SITE" and d.get("id")==1,"wrong actual transit target")
    check(m["deployment"]=="STR_SF_RELAY" and m["type"]=="STR_SF_OPENING_RELAY_MISSION" and m["detected"],"wrong opening site")
    check(abs(d["lon"]-m["lon"])<1e-10 and abs(d["lat"]-m["lat"])<1e-10,"wrong transit coordinate")
    return m
def visual_landing(expected,actual):
    # Prior human-verified evidence image includes the original stock landing popup.
    # Compare stable cream text pixels in distinct UI regions, not map/background or OCR.
    a=Image.open(expected).convert("RGB"); b=Image.open(actual).convert("RGB")
    check(a.size==b.size==(640,400),"unexpected landing screen geometry")
    boxes=[(157,78,357,110),(116,174,397,205),(139,308,182,332),(336,308,369,331)]
    scores=[]
    for box in boxes:
        x=list(a.crop(box).getdata()); y=list(b.crop(box).getdata())
        pts=[i for i,(r,g,bl) in enumerate(x) if r>=180 and g>=170 and bl>=135 and r>=g and g>=bl and r-bl<=95]
        check(len(pts)>=20,"reference landing text mask empty")
        scores.append(round(sum(max(abs(x[i][j]-y[i][j]) for j in range(3))<=9 for i in pts)/len(pts),3))
    print("LANDING_VISUAL_TEXT_MATCH",scores)
    return min(scores)>=.78
def main():
    content=ROOT/"build-duration/signal-frontier-source.zip"; check(sha(content.read_bytes())==EXPECTED_GAME,"candidate hash changed")
    source=unique(ROOT/"p0seed","in-transit.sav"); seed=source.read_bytes(); check(sha(seed)==EXPECTED_SEED,"genuine in-transit seed hash changed")
    reference=unique(ROOT/"p0seed","landing-check-2.png"); check(sha(reference.read_bytes())==EXPECTED_LANDING,"prior verified landing image hash changed")
    h,s=read(seed); site=transit(s); before_count=len(s.get("missionStatistics") or [])
    print("QUALIFIED_INPUT",EXPECTED_GAME,EXPECTED_SEED,EXPECTED_LANDING,site["id"])
    p=ROOT/"campaign-opening"; p.mkdir()
    def prepare(profile,data):
        (profile/"config").mkdir(parents=True)
        with ZipFile(content) as z: z.extractall(profile)
        for folder in ("common","standard"):
            shutil.copytree(ROOT/"oxce-src/bin"/folder,profile/"data"/folder)
        (profile/"config/options.cfg").write_text("options:\n  fullscreen: false\n  musicVolume: 0\n  soundVolume: 0\n  customInitialBase: false\nmods:\n  - id: signal-frontier\n    active: true\n")
        saves=profile/"user/signal-frontier"; saves.mkdir(exist_ok=True)
        slot=saves/"p0-observed.sav"; slot.write_bytes(data)
        return slot,saves/"_quick_.asav",profile/"user/openxcom.log"
    class Session:
        def __init__(self,profile,data,label):
            self.profile=profile; self.label=label; self.slot,self.quick,self.log=prepare(profile,data)
            self.console=(p/(label+"-console.txt")).open("w")
            command("mousemove",3,3)
            args=[str(STOCK),"-data",str(profile/"data"),"-user",str(profile/"user"),"-config",str(profile/"config"),"-load",self.slot.name]
            self.proc=sp.Popen(args,cwd=profile,env=dict(os.environ,SDL_AUDIODRIVER="dummy"),stdout=self.console,stderr=sp.STDOUT)
        def observe(self):
            return self.log.read_text(errors="replace") if self.log.exists() else ""
        def healthy(self):
            check(self.proc.poll() is None,"early native process exit")
            check(not any(bad in self.observe() for bad in ("[FATAL]","[ERROR]")),"stock log error")
        def wait(self,ready,reason,limit=12):
            end=time.monotonic()+limit
            while time.monotonic()<end:
                self.healthy()
                if ready(): return
                time.sleep(.1)
            raise RuntimeError(reason)
        def load(self):
            self.wait(lambda:"OpenXcom started successfully!" in self.observe(),"no startup",18)
            self.wait(lambda:"Loading saved game passed as parameter" in self.observe(),"no cold load request",15)
        def frame(self,label):
            x=p/(label+".png"); capture(x); self.healthy(); return x
        def f5(self,label,required=True,limit=4):
            check(not self.quick.exists(),"stale quicksave")
            command("key","F5")
            try: self.wait(lambda:self.quick.is_file() and self.quick.stat().st_size>0,"missing fresh F5 "+label,limit)
            except RuntimeError as err:
                if required or str(err)!="missing fresh F5 "+label: raise
                self.frame(label+"-blocked"); return None
            time.sleep(.5); self.healthy()
            raw=self.quick.read_bytes(); (p/(label+".sav")).write_bytes(raw); self.quick.unlink()
            check(raw.startswith(b"name: _quick_.asav"),"unexpected fresh F5 header")
            print("FRESH_NATIVE_SAVE",label,sha(raw),len(raw)); return raw
        def close(self):
            print("NATIVE_LOG",self.label,sha(self.observe().encode()),self.proc.poll())
            if self.proc.poll() is None:
                self.proc.terminate()
                try: self.proc.wait(timeout=3)
                except sp.TimeoutExpired: self.proc.kill();self.proc.wait()
            self.console.close()
            if self.log.exists(): shutil.copyfile(self.log,p/(self.label+"-openxcom.log"))
    def ocr(path,box=None):
        src=Image.open(path).convert("L")
        if box: src=src.crop(box)
        src=ImageOps.autocontrast(src).resize((src.width*4,src.height*4),Image.Resampling.NEAREST)
        dest=path.with_suffix(".ocr.png"); src.save(dest)
        words=sp.check_output(["tesseract",str(dest),"stdout","--psm","6" if box else "11"],stderr=sp.DEVNULL,text=True).upper()
        print("OCR",path.name,repr(words)); return words
    sess=Session(p/"first",seed,"first")
    try:
        sess.load(); time.sleep(.8); sess.frame("cold-in-transit")
        current=sess.f5("cold-in-transit",required=False,limit=2)
        if current:
            _,state=read(current); transit(state); print("PASS_NATIVE_COLD_TRANSIT_TARGET")
        # No blind landing action: the same stock dialog must match all four verified text regions.
        for n in range(8):
            time.sleep(1.0); frame=sess.frame("landing-"+str(n))
            if visual_landing(reference,frame):
                print("PASS_NATIVE_LANDING_SCREEN_MATCH"); break
        else: raise RuntimeError("no prior-verified landing screen match")
        click(80,160); time.sleep(1.4); sess.frame("mission-briefing")
        # Stock ConfirmLandingState::btnYesClick runs generator and pushes BriefingState;
        # actual saved tactical structure below independently validates the selected mission.
        command("key","Return"); time.sleep(1.6); sess.frame("mission-entry")
        command("key","Escape"); time.sleep(1.2); sess.frame("mission-battlescape")
        raw=sess.f5("tactical-opening",required=False)
        if raw is None:
            command("key","Return"); time.sleep(1.2); sess.frame("mission-battlescape-retry")
            raw=sess.f5("tactical-opening-retry")
        _,state=read(raw); bg=state.get("battleGame") or {}
        check(bg.get("missionType")=="STR_SF_RELAY","wrong generated tactical mission")
        units=bg.get("units") or []
        factions={i:sum(u.get("originalFaction",u.get("faction"))==i for u in units) for i in (0,1)}
        check(factions[0]==4 and factions[1]>=3,"wrong generated player/contact unit counts")
        craft,=state["bases"][0]["crafts"]
        check(craft.get("inBattlescape") is True,"campaign responder not in actual tactical")
        check(any(x.get("id")==site["id"] and x.get("inBattlescape") is True for x in state.get("missionSites",[])),"campaign site not in actual tactical")
        print("PASS_NATIVE_CAMPAIGN_OPENING_TACTICAL_ENTRY",json.dumps({"mission":bg["missionType"],"factions":factions,"site":site["id"],"turn":bg.get("turn")}))
        # Bounded legal extraction/abort explicitly not a victory claim. Do not edit save or use debug mode.
        command("key","a"); time.sleep(.8); abort=sess.frame("abort-confirmation")
        words=ocr(abort,(0,0,640,290))
        check(("ABORT" in words or "ABOR" in words) and ("MISSION" in words or "MISS" in words),"abort dialog not recognized")
        command("key","Return"); time.sleep(1.8); debrief=sess.frame("mission-debrief")
        print("DEBRIEF_SCREEN_OBSERVED",sha(debrief.read_bytes()))
        # Stock DebriefingState accepts Return; final geo state and mission statistic are strict independent gates.
        command("key","Return"); time.sleep(1.4); sess.frame("post-debrief")
        post=sess.f5("post-result",required=False)
        if post is None:
            command("key","Return"); time.sleep(.8); sess.frame("post-debrief-retry")
            post=sess.f5("post-result-retry")
        _,state=read(post)
        check(not state.get("battleGame"),"not strategic post-result state")
        stats=state.get("missionStatistics") or []
        check(len(stats)==before_count+1,"missing exactly one new native mission statistic")
        result=stats[-1]; check(result.get("type")=="STR_SF_RELAY","wrong post-result mission type")
        print("PASS_NATIVE_DEBRIEF_ABORT_RESULT",json.dumps(result,sort_keys=True))
        check(sess.slot.read_bytes()==seed,"source cold slot modified")
    except Exception:
        print("NATIVE_FAILURE",sess.observe()[-5000:]); capture(p/"failure.png"); raise
    finally: sess.close()
    # Independent fresh profile/process cold reload of unchanged native result bytes.
    sess=Session(p/"reopen",post,"reopen")
    try:
        sess.load(); time.sleep(1.0); sess.frame("post-result-cold-open")
        reread=sess.f5("post-result-cold")
        _,state=read(reread)
        check(not state.get("battleGame") and (state.get("missionStatistics") or [])==stats,"post-result cold reload lost mission statistics")
        check(sess.slot.read_bytes()==post,"post-result input changed")
        print("PASS_NATIVE_POST_RESULT_COLD_RELOAD",sha(reread))
    except Exception:
        print("NATIVE_FAILURE",sess.observe()[-5000:]); capture(p/"reopen-failure.png"); raise
    finally: sess.close()
if __name__=="__main__": main()
