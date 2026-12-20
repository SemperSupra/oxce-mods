"""Bounded public native A/B ferry replay; captures and state checks, no save edits."""
from pathlib import Path
import os
import subprocess as sp
import time
from zipfile import ZipFile
from PIL import Image, ImageChops

from reload import ROOT, STOCK, CONTENT, STARTERS, sha, check, capture, command, click, roundtrip
from verify_ferry import verify, PILOT_SHA

def branch(choice, original):
    p = ROOT / ("ferry-" + choice)
    (p / "config").mkdir(parents=True)
    with ZipFile(CONTENT) as z:
        z.extractall(p)
    import shutil
    for folder in ("common", "standard"):
        shutil.copytree(ROOT / "oxce-src/bin" / folder, p / "data" / folder)
    (p / "config/options.cfg").write_text(
        "options:\n  fullscreen: false\n  musicVolume: 0\n  soundVolume: 0\n"
        "mods:\n  - id: signal-frontier\n    active: true\n")
    saves = p / "user/signal-frontier"
    saves.mkdir(exist_ok=True)
    source = saves / "02 - Pilot waiting.sav"
    source.write_bytes(original)
    quick = saves / "_quick_.asav"
    log = p / "user/openxcom.log"
    check(not log.exists() and not quick.exists(), "profile not clean")
    command("mousemove", 3, 3)
    argv = [str(STOCK), "-data", str(p / "data"), "-user", str(p / "user"),
            "-config", str(p / "config"), "-load", source.name]
    with (p / "console.txt").open("w") as console:
        proc = sp.Popen(argv, cwd=p, env=dict(os.environ, SDL_AUDIODRIVER="dummy"),
                        stdout=console, stderr=sp.STDOUT)
        def observe():
            return log.read_text(errors="replace") if log.exists() else ""
        def healthy():
            check(proc.poll() is None, "early stock process exit")
            check(not any(bad in observe() for bad in ("[FATAL]", "[ERROR]", "cutscene definition empty")), "stock log error")
        def wait(ready, cause, seconds=12):
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                healthy()
                if ready():
                    return
                time.sleep(.1)
            raise RuntimeError(cause)
        def frame(name, retain=False):
            path = p / (choice + "-" + name + ".png")
            if retain:
                capture(path)
            else:
                sp.run(["scrot", "-o", str(path)], check=True)
                check(Image.open(path).size == (640,400), "unexpected dimensions")
                print("FRAME_HASH", path.name, sha(path.read_bytes()))
            healthy()
            return Image.open(path).convert("RGB")
        def step(name, x, y, retain=False, significant=False):
            before = frame(name + "-before")
            print("INPUT", choice, name, x, y)
            click(x,y)
            after = frame(name + "-after", retain)
            diff = sum(pixel != (0,0,0) for pixel in ImageChops.difference(before, after).getdata())
            print("SCREEN_DELTA", name, diff)
            if significant:
                check(diff > 1000, "missing expected screen transition " + name)
            return after
        def f5(label):
            check(not quick.exists(), "stale quicksave")
            command("key", "F5")
            wait(lambda: quick.exists() and quick.stat().st_size > 0, "missing fresh F5 " + label, 7)
            time.sleep(.7)
            healthy()
            data = quick.read_bytes()
            check(data.startswith(b"name: _quick_.asav"), "unexpected quicksave header")
            check(source.read_bytes() == original, "published source slot changed")
            print("FRESH_F5", choice, label, sha(data), len(data))
            (p / (label + ".sav")).write_bytes(data)
            quick.unlink() # only the disposable fresh F5; preserved above
            return data
        try:
            wait(lambda: "OpenXcom started successfully!" in observe(), "no startup", 15)
            time.sleep(1.25)
            loading = "Loading saved game passed as parameter"
            if loading not in observe():
                command("key", "Escape")
            wait(lambda: loading in observe(), "no load request")
            time.sleep(1.8)
            before = f5("before")
            step("base",284,17, significant=True)
            step("research",259,129, significant=True)
            step("projects",80,183, retain=True, significant=True)
            step("select",144,58 if choice=="light" else 66, retain=True, significant=True)
            print("INPUT", choice, "allocate-all", 201,107, "right")
            command("mousemove",403,215,"sleep","0.12","mousedown",3,"sleep","0.1","mouseup",3)
            time.sleep(.9)
            frame("allocated", True)
            step("project-ok",214,153, significant=True)
            step("list-ok",210,153, significant=True)
            step("research-ok",239,184, significant=True)
            step("base-ok",256,194, significant=True)
            step("day",300,146)
            time.sleep(5)
            frame("completion-candidate", True)
            step("report",213,154, retain=True, significant=True)
            step("archive-ok",20,11, significant=True)
            step("new-research-ok",158,156, retain=True)
            step("day-for-event",300,146)
            time.sleep(2)
            frame("event-candidate", True)
            step("event-ok",152,167, retain=True, significant=True)
            after = f5("after")
            healthy()
            return before, after
        except Exception:
            print("NATIVE_FAILURE", choice, observe()[-2500:])
            frame("failure", True)
            raise
        finally:
            print("LOG", choice, sha(observe().encode()), proc.poll())
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except sp.TimeoutExpired:
                    proc.kill()
                    proc.wait()

def main():
    check(sha(CONTENT.read_bytes()) == "c4bd4d9f42c1989690598b49201354baec9d44f27817ec26c03176da5128af70", "wrong game")
    check(sha(STARTERS.read_bytes()) == "acd1be16f64d385974577590552aed4413b77a3478a070a4f6e547542791478e", "wrong starters")
    with ZipFile(STARTERS) as z:
        original = z.read("02 - Pilot waiting.sav")
    check(sha(original) == PILOT_SHA, "wrong pilot slot")
    passed = []
    for choice in ("light","dark"):
        try:
            before, after = branch(choice, original)
            cold = roundtrip("ferry-" + choice + "-reopen", "reopen.sav", after)
            print("FERRY_RESULT", verify(original,before,after,cold,choice))
            passed.append(choice)
        except Exception as exc:
            print("FAILED_CHOICE", choice, repr(exc))
    print("FERRY_STATE_ONLY", passed, "review visible UI captures independently")
    check(passed == ["light","dark"], "incomplete A/B native branch trial")

if __name__ == "__main__":
    main()
