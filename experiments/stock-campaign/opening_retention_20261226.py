"""Bounded public-only stock New Game -> actual named base -> actual opening relay detection."""
import base64
import json
import os
import shutil
import subprocess as sp
import time
from zipfile import ZipFile
from reload import ROOT, STOCK, CONTENT, sha, check, capture, command, click
from verify_campaign import inspect, progress
from datetime import datetime
CELL=os.environ["CELL"]
CONTENT=ROOT/("build" if CELL=="baseline" else "build-duration")/"signal-frontier-source.zip"

def main():
    print("EXACT_GAME",CELL,sha(CONTENT.read_bytes()))
    p=ROOT/"campaign-opening"
    (p/"config").mkdir(parents=True)
    with ZipFile(CONTENT) as z: z.extractall(p)
    for folder in ("common","standard"):
        shutil.copytree(ROOT/"oxce-src/bin"/folder,p/"data"/folder)
    (p/"config/options.cfg").write_text("options:\n  fullscreen: false\n  musicVolume: 0\n  soundVolume: 0\n  customInitialBase: false\nmods:\n  - id: signal-frontier\n    active: true\n")
    saves=p/"user/signal-frontier"
    saves.mkdir(exist_ok=True)
    quick=saves/"_quick_.asav"
    log=p/"user/openxcom.log"
    check(not log.exists() and not quick.exists(),"unclean profile")
    command("mousemove",3,3)
    argv=[str(STOCK),"-data",str(p/"data"),"-user",str(p/"user"),"-config",str(p/"config")]
    with (p/"console.txt").open("w") as console:
        proc=sp.Popen(argv,cwd=p,env=dict(os.environ,SDL_AUDIODRIVER="dummy"),stdout=console,stderr=sp.STDOUT)
        def observe():
            return log.read_text(errors="replace") if log.exists() else ""
        def healthy():
            check(proc.poll() is None,"early process exit")
            check(not any(bad in observe() for bad in ("[FATAL]","[ERROR]")),"stock log error")
        def wait(ready,reason,seconds=12):
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                healthy()
                if ready(): return
                time.sleep(.1)
            raise RuntimeError(reason)
        def frame(name):
            capture(p/(name+".png")); healthy()
        def f5(label):
            check(not quick.exists(),"stale quicksave")
            command("key","F5")
            try:
                wait(lambda:quick.is_file() and quick.stat().st_size>0,"missing fresh F5 "+label,3)
            except RuntimeError as err:
                if str(err)!="missing fresh F5 "+label: raise
                frame(label+"-blocked")
                return None
            time.sleep(.8); healthy()
            raw=quick.read_bytes()
            (p/(label+".sav")).write_bytes(raw); quick.unlink()
            check(raw.startswith(b"name: _quick_.asav"),"unexpected quicksave header")
            print("FRESH_CAMPAIGN_F5",label,sha(raw),len(raw))
            val=inspect(raw)
            print("CAMPAIGN_STATE",label,json.dumps(val,sort_keys=True))
            if label.startswith("baseline-") or val["opening_detected"]:
                encoded=base64.b64encode(raw).decode()
                for i in range(0,len(encoded),3200):
                    print("SAVE_FRAME",label,i,encoded[i:i+3200])
            return val
        def snapshot(label):
            # Known stock event/contact windows accept Escape. Press only when
            # F5 blocked, capture actual popup before dismissal, bounded twice.
            for attempt in range(3):
                state=f5(label+"-"+str(attempt))
                if state is not None: return state
                if attempt<2:
                    command("key","Escape")
                    time.sleep(.2)
                    # A queued event can block keyboard speed controls. Dismiss
                    # it first, then select the slowest speed before retrying F5.
                    stop_timer()
                    time.sleep(.2)
            raise RuntimeError("no geoscape F5 after bounded popup attempts")
        def stop_timer():
            # Five seconds is the slowest speed. Keyboard speed option is
            # less likely to accidentally select a different popup button.
            command("key","1"); time.sleep(.3)
        try:
            wait(lambda:"OpenXcom started successfully!" in observe(),"no startup",18)
            time.sleep(1.25)
            wait(lambda:"cutscene definition empty: intro" in observe(),"stock default intro path not witnessed",10)
            print("PASS_NATIVE_DEFAULT_INTRO_NOOP_RULE_MENU")
            time.sleep(1.6); frame("menu")
            click(108,99); frame("difficulty")
            click(116,171); frame("placement")
            # Stock center 128,100; initial zoom radius ~90; orthographic
            # 22.3 E, 1.3 S => 162,102. Real placement checked by F5 radians.
            click(162,102); frame("naming")
            command("key","End")
            command("key","--repeat","48","--delay","5","BackSpace")
            command("type","--delay","100","Relay Test")
            frame("typed-name")
            command("key","Return"); time.sleep(.9)
            frame("named-base")
            base=snapshot("baseline")
            check(b"playIntro: true" in (p/"baseline-0.sav").read_bytes() if (p/"baseline-0.sav").exists() else any(b"playIntro: true" in f.read_bytes() for f in p.glob("baseline-*.sav")),"stock default playIntro true not saved")
            print("PASS_NATIVE_NEW_CAMPAIGN_BASE",json.dumps(base,sort_keys=True))
            if base["opening_detected"]: raise RuntimeError("unexpected opening already present before pulses")
            # Short pulse at 5-minute speed then immediate slow speed; actual saved gaps are bounded.
            previous=base
            for n in range(1,121):
                command("key","3","sleep","0.06","key","1")
                after=progress(base,snapshot("pulse-"+str(n)))
                gap=(datetime.fromisoformat(after["stamp"])-datetime.fromisoformat(previous["stamp"])).total_seconds()
                check(0<=gap<=1800,"harness coverage gap exceeds 30 game minutes: "+str(gap))
                previous=after
                if after["opening_detected"]:
                    frame("opening-detected")
                    print("OPENING_SITE",CELL,json.dumps(after["opening_detected"],sort_keys=True))
                    if CELL=="duration":
                        site=after["opening_detected"][0]
                        check((site["secondsRemaining"] or 0)>3600,"duration not demonstrably positive")
                        time.sleep(2); recheck=progress(after,snapshot("opening-retained"))
                        check(any(s["id"]==site["id"] and (s["secondsRemaining"] or 0)>0 for s in recheck["opening_detected"]),"opening site did not persist across second actual F5")
                        print("PASS_NATIVE_OPENING_POSITIVE_DURATION_AND_RETENTION")
                    else:
                        print("BASELINE_SITE_OBSERVED")
                    return
                if "STR_SF_OPENING_RELAY_MISSION" in base["active_missions"] and "STR_SF_OPENING_RELAY_MISSION" not in after["active_missions"]:
                    print("OPENING_MISSION_ENDED_WITHOUT_RETAINED_SITE",CELL)
                    check(CELL=="baseline","duration candidate failed to retain opening site")
                    return
            raise RuntimeError("no opening disposition in bounded timer window")
        except Exception:
            print("NATIVE_FAILURE",observe()[-5000:]); capture(p/"failure.png"); raise
        finally:
            print("LOG",sha(observe().encode()),proc.poll())
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=3)
                except sp.TimeoutExpired: proc.kill();proc.wait()
if __name__=="__main__": main()
