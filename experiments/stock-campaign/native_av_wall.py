"""Public-only stock OXCE audiovisual and movement qualification, disposable profiles."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import time
import wave
from array import array
from zipfile import ZipFile
from PIL import Image
import yaml
from verify_campaign import inspect

ROOT = Path(os.environ["RUNNER_TEMP"])
STOCK = ROOT / "oxce-build/bin/openxcom"
CONTENT = ROOT / "build/signal-frontier-source.zip"
EVIDENCE = ROOT / "av-evidence"
EVIDENCE.mkdir(exist_ok=True)
NAME = "Relay Test"
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def require(test, reason):
    if not test: raise RuntimeError(reason)
def command(*args):
    sp.run(["xdotool", *map(str,args)], check=True)
def click(x,y):
    command("mousemove",2*x+1,2*y+1,"sleep","0.12","mousedown",1,"sleep","0.1","mouseup",1)
    time.sleep(.9)
def capture(label):
    path = EVIDENCE/(label+".png")
    sp.run(["scrot","-o",str(path)],check=True)
    require(Image.open(path).size == (640,400),"incorrect screenshot dimensions")
    print("CAPTURE",label,sha(path))
def profile(label, volume, saved=None):
    p=ROOT/("av-profile-"+label)
    (p/"config").mkdir(parents=True)
    with ZipFile(CONTENT) as z: z.extractall(p)
    for folder in ("common","standard"):
        shutil.copytree(ROOT/"oxce-src/bin"/folder,p/"data"/folder)
    (p/"config/options.cfg").write_text(
        f"options:\n  fullscreen: false\n  displayWidth: 640\n  displayHeight: 400\n  musicVolume: {volume}\n  soundVolume: 0\n  customInitialBase: false\nmods:\n  - id: signal-frontier\n    active: true\n")
    saves=p/"user/signal-frontier"
    saves.mkdir(exist_ok=True)
    argv=[str(STOCK),"-data",str(p/"data"),"-user",str(p/"user"),"-config",str(p/"config")]
    if saved is not None:
        shutil.copyfile(saved,saves/"reopen.sav")
        argv += ["-load","reopen.sav"]
    return p,saves,argv
def scenario(label, volume, mode, saved=None):
    p,saves,argv=profile(label,volume,saved)
    log=p/"user/openxcom.log"
    quick=saves/"_quick_.asav"
    console= (EVIDENCE/(label+"-console.txt")).open("w")
    proc=sp.Popen(argv,cwd=p,env=dict(os.environ,SDL_AUDIODRIVER="pulse"),stdout=console,stderr=sp.STDOUT)
    def observe():
        return log.read_text(errors="replace") if log.exists() else ""
    def healthy():
        require(proc.poll() is None,"stock exited")
        require(not any(bad in observe() for bad in ("[FATAL]","[ERROR]","cutscene definition empty")),"stock log error")
    def wait(ready,why,seconds=15):
        stop=time.monotonic()+seconds
        while time.monotonic()<stop:
            healthy()
            if ready(): return
            time.sleep(.1)
        raise RuntimeError(why)
    def f5():
        require(not quick.exists(),"stale quicksave")
        command("key","F5")
        wait(lambda:quick.is_file() and quick.stat().st_size>0,"no fresh F5",7)
        time.sleep(.8);healthy()
        dst=EVIDENCE/(label+".sav")
        shutil.copyfile(quick,dst)
        print("NATIVE_F5",label,sha(dst),dst.stat().st_size)
        return dst
    try:
        wait(lambda:"OpenXcom started successfully!" in observe(),"startup absent",20)
        time.sleep(1.25)
        if saved is not None:
            loading="Loading saved game passed as parameter"
            if loading not in observe(): command("key","Escape")
            wait(lambda:loading in observe(),"reload absent",12)
            time.sleep(1.8)
            capture(label+"-reopen")
            slot=f5()
            print("COLD_SAVE_STATE",json.dumps(inspect(slot.read_bytes()),sort_keys=True))
            print("PASS_NATIVE_COLD_RELOAD_BASE_NAME",label)
            return slot
        command("key","Escape");time.sleep(1.6);capture(label+"-menu")
        if mode=="battle":
            # Ordinary stock New Battle. Exact screen captures are retained even on failure.
            click(210,100);capture(label+"-setup")
            click(58,184);capture(label+"-briefing")
            click(160,173);capture(label+"-inventory")
            click(255,11);time.sleep(2);capture(label+"-tactical")
            slot=f5()
            raw=slot.read_bytes()
            h, state = yaml.safe_load_all(raw)
            require(h["version"] == "Extended 8.6.5" and h["mods"] == ["signal-frontier ver: 0.1.0"],"wrong engine or master")
            require(isinstance(state.get("battleGame"),dict),"not a tactical save")
            print("TACTICAL_STATE_KEYS", sorted(state["battleGame"]))
            print("PASS_NATIVE_TACTICAL_SAVE",label)
            return slot
        click(108,99);capture(label+"-difficulty")
        click(116,171);capture(label+"-placement")
        click(162,102);capture(label+"-naming")
        command("key","End")
        command("key","--repeat","48","--delay","5","BackSpace")
        command("type","--delay","100",NAME)
        capture(label+"-typed")
        command("key","Return");time.sleep(.9);capture(label+"-geoscape")
        slot=f5()
        print("FRESH_SAVE_STATE",json.dumps(inspect(slot.read_bytes()),sort_keys=True))
        print("PASS_NATIVE_BASE_NAME",label)
        # Capture actual SDL output through PulseAudio monitor in a steady geoscape interval.
        audio=EVIDENCE/(label+".pcm")
        with audio.open("wb") as stream:
            rec=sp.Popen(["parec","--raw","--device=oxce_avqa.monitor","--format=s16le","--rate=22050","--channels=1"],stdout=stream,stderr=sp.DEVNULL)
            try:
                for _ in range(10):
                    time.sleep(1);healthy()
            finally:
                rec.terminate()
                try: rec.wait(timeout=3)
                except sp.TimeoutExpired: rec.kill();rec.wait()
        raw=audio.read_bytes();raw=raw[:len(raw)//2*2]
        with wave.open(str(audio.with_suffix(".wav")),"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(22050);w.writeframes(raw)
        a=array("h");a.frombytes(raw)
        stats={"samples":len(a),"peak":max(map(abs,a),default=0),"above32":sum(abs(v)>32 for v in a),"clipped":sum(abs(v)>=32767 for v in a)}
        print("NATIVE_PCM",label,json.dumps(stats))
        require(stats["samples"]>=88200,"too little capture")
        if volume:
            require(stats["peak"]>100 and stats["above32"]>=2205 and stats["clipped"]==0,"active PCM not qualified")
        else:
            require(stats["peak"]<=2,"mute control not silent")
        return slot
    except Exception:
        capture(label+"-failure")
        print("NATIVE_FAILURE",label,observe()[-2400:])
        raise
    finally:
        if proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=4)
            except sp.TimeoutExpired: proc.kill();proc.wait()
        console.close()
        if log.exists(): shutil.copyfile(log,EVIDENCE/(label+"-engine.log"))

def main():
    print("CANDIDATE_SHA256",sha(CONTENT))
    print("STOCK_SHA256",sha(STOCK))
    results={}
    active=None
    for label,volume,mode in [("active",80,"campaign"),("muted",0,"campaign"),("battle",0,"battle")]:
        try:
            slot=scenario(label,volume,mode)
            results[label]="PASS"
            if label=="active": active=slot
        except Exception as e:
            results[label]="FAIL: "+str(e)
    if active:
        try:
            scenario("cold",0,"campaign",active)
            results["cold_reload"]="PASS"
        except Exception as e: results["cold_reload"]="FAIL: "+str(e)
    else: results["cold_reload"]="NOT_RUN"
    results["wall_player_ai_path"]="NOT_RUN_NO_MOVEMENT_ORACLE"
    results["door_states"]="NOT_RUN"
    results["marker_recognition"]="REQUIRES_SCREEN_REVIEW"
    results["track_identity_and_human_listening"]="NOT_RUN"
    (EVIDENCE/"results.json").write_text(json.dumps(results,indent=2))
    print("NATIVE_RESULTS",json.dumps(results))
    require(all(results[k]=="PASS" for k in ("active","muted","battle","cold_reload")),"incomplete native smoke")

if __name__=="__main__": main()
