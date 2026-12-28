"""Native survey victory attempt from genuine tactical save; ordinary UI inputs and read-only state oracle."""
import json, os, shutil, subprocess as sp, time
from pathlib import Path
from zipfile import ZipFile
from PIL import Image, ImageOps
import yaml
from reload import ROOT, STOCK, sha, check, capture, command, click
from verify_campaign import inspect, progress

EXPECTED_GAME = {"Landing": "c3cce4904d4ec57ee665bf465fd2ebc08791eed6dd2ed59c3ed4a309e67c4c0e",
                 "Midmission": "fcc01e5131a85697ae42f97e00734450d8342a42c554f72ed28b033099063e91",
                 "Aftermath": "fcc01e5131a85697ae42f97e00734450d8342a42c554f72ed28b033099063e91"}[os.environ["CELL"]]
def unique(root,name):
    a=list(root.rglob(name)); check(len(a)==1,"missing/ambiguous "+name); return a[0]
def read(raw):
    h,s=yaml.safe_load_all(raw)
    check(h["version"]=="Extended 8.6.5" and h["mods"]==["signal-frontier ver: 0.1.0"],"wrong stock or original master")
    return h,s
def main():
    content=ROOT/"build-duration/signal-frontier-source.zip"; check(sha(content.read_bytes())==EXPECTED_GAME,"candidate hash changed")
    idx,name,digest={
      "Landing":("01","tactical-opening-retry.sav","8a8bbc85d82919f26cdfe2134c48b5b1914ee43b99d26c5a3373534feb666cd1"),
      "Midmission":("02","054-end-turn-4-2.sav","08d3f288fb090ad7f29d2438cd290dd39cee51fb1b7414d503e4fc7e39f48e99"),
      "Aftermath":("03","post-victory-cold.sav","9841b869f2dabc1e7cebb7eaa78b7e02a5587344088fca63f6885c020f7c81a6")
    }[os.environ["CELL"]]
    seed=unique(ROOT/"p0seed",name).read_bytes()
    check(sha(seed)==digest,"fixture")
    _,before=read(seed)
    slotname="Relay-"+idx+"-"+os.environ["CELL"]+".sav"
    p=ROOT/"campaign-opening"; p.mkdir()
    def prepare(profile,data):
        (profile/"config").mkdir(parents=True)
        with ZipFile(content) as z: z.extractall(profile)
        for folder in ("common","standard"):
            shutil.copytree(ROOT/"oxce-src/bin"/folder,profile/"data"/folder)
        (profile/"config/options.cfg").write_text("options:\n  fullscreen: false\n  musicVolume: 0\n  soundVolume: 0\n  customInitialBase: false\nmods:\n  - id: signal-frontier\n    active: true\n")
        saves=profile/"user/signal-frontier"; saves.mkdir(exist_ok=True)
        slot=saves/slotname; slot.write_bytes(data)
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
    sess=Session(p/"first",seed,"first")
    try:
        sess.load();time.sleep(1.3);sess.frame("entry")
        raw=sess.f5("observed",False)
        if not raw:
            command("key","Return");time.sleep(1);raw=sess.f5("observed")
        _,after=read(raw)
        for k in ("soldiers","items"):
            check(before["bases"][0][k]==after["bases"][0][k],k)
        check(before.get("missionStatistics")==after.get("missionStatistics"),"stats")
        if idx=="03":
            check(not after.get("battleGame") and after["missionStatistics"][0]["score"]==16,"aftermath")
        else:
            for g in (before,after):g["battleGame"].pop("animFrame",None)
            check(before["battleGame"]==after["battleGame"],"battle changed")
        check(sess.slot.read_bytes()==seed,"input modified")
        print("PASS_PRACTICE",slotname,digest,sha(raw))
    finally:sess.close()
if __name__=="__main__":main()
