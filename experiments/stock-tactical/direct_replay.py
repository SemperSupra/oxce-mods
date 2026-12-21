"""Disposable public-only stock New Battle movement/turn witness, not campaign."""
import os
import shutil
import subprocess as sp
import time
from zipfile import ZipFile
from reload import ROOT, STOCK, CONTENT, sha, check, capture, command, click
from verify_tactical import read, choose_neighbor, movement, next_turn

def main(seed_only=False, profile_name="direct-tactical"):
    check(sha(CONTENT.read_bytes()) == "c4bd4d9f42c1989690598b49201354baec9d44f27817ec26c03176da5128af70","wrong game")
    p=ROOT/profile_name
    (p/"config").mkdir(parents=True)
    with ZipFile(CONTENT) as z: z.extractall(p)
    for folder in ("common","standard"):
        shutil.copytree(ROOT/"oxce-src/bin"/folder,p/"data"/folder)
    (p/"config/options.cfg").write_text(
      "options:\n  fullscreen: false\n  musicVolume: 0\n  soundVolume: 0\n  skipNextTurnScreen: true\n  battleNewPreviewPath: 0\n"
      "mods:\n  - id: signal-frontier\n    active: true\n")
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
            check(not any(bad in observe() for bad in ("[FATAL]","[ERROR]","cutscene definition empty")),"stock log error")
        def wait(ready,reason,seconds=12):
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                healthy()
                if ready(): return
                time.sleep(.1)
            raise RuntimeError(reason)
        def frame(name):
            capture(p/(name+".png"))
            healthy()
        def f5(label):
            check(not quick.exists(),"stale quicksave")
            command("key","F5")
            wait(lambda:quick.is_file() and quick.stat().st_size>0,"missing fresh F5 "+label,9)
            time.sleep(.8)
            healthy()
            raw=quick.read_bytes()
            (p/(label+".sav")).write_bytes(raw)
            quick.unlink()
            print("FRESH_TACTICAL_F5",label,sha(raw),len(raw))
            read(raw)
            return raw
        try:
            wait(lambda:"OpenXcom started successfully!" in observe(),"no startup",18)
            time.sleep(1.25)
            command("key","Escape")
            time.sleep(1.6)
            frame("menu")
            click(210,100); frame("new-battle")
            click(58,184); frame("briefing")
            click(160,173); frame("inventory")
            click(254,12); time.sleep(2.5); frame("initial-battle")
            command("key","Home"); time.sleep(.6)
            before=f5("before")
            if seed_only:
                check(read(before)[0]["turn"] == 1, "unexpected seed turn")
                print("NATIVE_PRETURN_SEED", profile_name, sha(before), len(before))
                return before
            target,point=choose_neighbor(before)
            print("TARGET",target,"logical",point)
            command("key","Home"); time.sleep(.5)
            frame("centered")
            click(*point); time.sleep(3)
            frame("after-move")
            after=f5("after-move")
            print("PLAYER_MOVEMENT",movement(before,after,target))
            command("key","BackSpace"); time.sleep(12)
            frame("after-end-turn")
            later=f5("after-turn")
            print("NEXT_TURN",next_turn(after,later))
            print("DIRECT_SANDBOX_ONLY: no campaign/debrief/reload qualification")
        except Exception:
            print("NATIVE_FAILURE",observe()[-5000:])
            capture(p/"failure.png")
            raise
        finally:
            print("LOG",sha(observe().encode()),proc.poll())
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=3)
                except sp.TimeoutExpired:
                    proc.kill();proc.wait()
if __name__=="__main__": main()

