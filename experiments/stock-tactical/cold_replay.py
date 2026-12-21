"""Cold stock tactical reload then actual abort/debrief. Direct sandbox only."""
import os
import shutil
import subprocess as sp
import time
from zipfile import ZipFile
from PIL import Image,ImageChops
from reload import ROOT,STOCK,CONTENT,sha,check,capture,command,click
from direct_replay import main as generate_native_save
from verify_cold import compare

def cold(original):
    p=ROOT/"cold-tactical"
    (p/"config").mkdir(parents=True)
    with ZipFile(CONTENT) as z: z.extractall(p)
    for folder in ("common","standard"):
        shutil.copytree(ROOT/"oxce-src/bin"/folder,p/"data"/folder)
    (p/"config/options.cfg").write_text(
      "options:\n  fullscreen: false\n  musicVolume: 0\n  soundVolume: 0\n  skipNextTurnScreen: true\n  battleNewPreviewPath: 0\n"
      "mods:\n  - id: signal-frontier\n    active: true\n")
    saves=p/"user/signal-frontier"
    saves.mkdir(exist_ok=True)
    source=saves/"cold-input.sav"; source.write_bytes(original)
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
            check(proc.poll() is None,"cold process exited")
            check(not any(bad in observe() for bad in ("[FATAL]","[ERROR]","cutscene definition empty")),"stock log error")
        def wait(ready,reason,seconds=12):
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                healthy()
                if ready(): return
                time.sleep(.1)
            raise RuntimeError(reason)
        def frame(name):
            path=p/(name+".png")
            capture(path);healthy()
            return Image.open(path).convert("RGB")
        def diff(a,b):
            return sum(px!=(0,0,0) for px in ImageChops.difference(a,b).getdata())
        try:
            print("COLD_PROCESS",proc.pid,sha(original))
            wait(lambda:"OpenXcom started successfully!" in observe(),"no startup",18)
            time.sleep(1.25)
            command("key","Escape");time.sleep(1.6)
            command("mousemove",3,3);menu=frame("cold-menu")
            click(109,128); listing=frame("cold-list")
            check(diff(menu,listing)>4000,"no Load Game transition")
            click(100,46);time.sleep(3)
            battle=frame("cold-loaded")
            check(diff(listing,battle)>4000,"no loaded transition")
            command("key","F5")
            wait(lambda:quick.is_file() and quick.stat().st_size>0,"no fresh tactical quicksave",9)
            time.sleep(.8);healthy()
            data=quick.read_bytes()
            check(source.read_bytes()==original,"source tactical save changed")
            print("COLD_TACTICAL_F5",sha(data),len(data),compare(original,data))
            click(256,168); abort=frame("abort-confirmation")
            check(diff(battle,abort)>4000,"no abort confirmation")
            click(76,118); debrief=frame("debrief")
            check(diff(abort,debrief)>4000,"no debrief transition")
            click(36,186); command("mousemove",3,3);time.sleep(1)
            final=frame("returned-menu")
            check(diff(menu,final)<2800,"did not return to same main menu")
            check(source.read_bytes()==original,"source save changed after debrief")
            print("DIRECT_COLD_AND_RETURN",sha(original),"screen review required; no campaign outcome")
        except Exception:
            print("NATIVE_FAILURE",observe()[-5000:])
            capture(p/"cold-failure.png")
            raise
        finally:
            print("COLD_LOG",sha(observe().encode()),proc.poll())
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=3)
                except sp.TimeoutExpired:
                    proc.kill();proc.wait()

if __name__=="__main__":
    generate_native_save()
    cold((ROOT/"direct-tactical/after-turn.sav").read_bytes())
