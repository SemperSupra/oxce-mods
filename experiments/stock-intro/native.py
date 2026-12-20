"""Disposable, public-content-only native smoke experiment. No engine patches."""
import base64
import hashlib
from pathlib import Path
import os
import shutil
import subprocess as sp
import time
from zipfile import ZipFile

from PIL import Image, ImageChops

ROOT = Path(os.environ["RUNNER_TEMP"])
STOCK = ROOT / "oxce-build/bin/openxcom"
ORACLE = ROOT / "startup.awk"
PREVIEW = ROOT / "preview.zip"
CONTENT = ROOT / "build/signal-frontier-source.zip"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def compare():
    with ZipFile(PREVIEW) as old, ZipFile(CONTENT) as new:
        check(len(new.namelist()) == len(set(new.namelist())) == 135, "candidate count")
        check(sorted(new.namelist()) == sorted(old.namelist()), "file list changed")
        delta = [p for p in sorted(old.namelist()) if old.read(p) != new.read(p)]
        print("CONTENT_DELTA", delta, "SHA256", sha(CONTENT))
        check(delta == ["user/mods/signal-frontier/Language/en-US.yml",
                        "user/mods/signal-frontier/Ruleset/11-display.rul"], "unexpected package drift")


def capture(path):
    sp.run(["scrot", "-o", str(path)], check=True)
    screen = Image.open(path).convert("RGB")
    check(screen.size == (640, 400), "expected 2x display")
    screen.save(path, optimize=True)
    print("CAPTURE", path.name, sha(path), len(path.read_bytes()))
    data = base64.b64encode(path.read_bytes()).decode()
    for i in range(0, len(data), 3200):
        print("FRAME", path.name, i, data[i:i+3200])
    return screen


def click(x, y):
    sp.run(["xdotool", "mousemove", str(2*x+1), str(2*y+1), "sleep", "0.15",
            "mousedown", "1", "sleep", "0.12", "mouseup", "1"], check=True)
    time.sleep(1.0)


def different(a, b):
    # Exclude two small mouse positions by requiring more than a cursor of change.
    return sum(1 for rgb in ImageChops.difference(a, b).getdata() if rgb != (0, 0, 0))


def run(mode):
    p = ROOT / ("profile-" + mode)
    (p / "config").mkdir(parents=True)
    with ZipFile(PREVIEW if mode == "preview" else CONTENT) as z:
        z.extractall(p)
    for folder in ["common", "standard"]:
        shutil.copytree(ROOT / "oxce-src/bin" / folder, p / "data" / folder)
    cfg = p / "config/options.cfg"
    cfg.write_text("options:\n  fullscreen: false\n  musicVolume: 0\n  soundVolume: 0\n"
                   "mods:\n  - id: signal-frontier\n    active: true\n")
    log = p / "user/openxcom.log"
    check(not log.exists() and "playIntro" not in cfg.read_text(), "fresh defaults")
    argv = [str(STOCK), "-data", str(p / "data"), "-user", str(p / "user"), "-config", str(p / "config")]
    sp.run(["xdotool", "mousemove", "3", "3"], check=True)
    with (p / "console.txt").open("w") as console:
        proc = sp.Popen(argv, cwd=p, env=dict(os.environ, SDL_AUDIODRIVER="dummy"),
                        stdout=console, stderr=sp.STDOUT)
        try:
            def observe():
                return log.read_text(errors="replace") if log.exists() else ""

            def healthy():
                msg = observe()
                check(proc.poll() is None, "early process exit")
                check(not any(bad in msg for bad in ["[FATAL]", "[ERROR]", "cutscene definition empty"]),
                      "startup or cutscene error")
                sp.run(["awk", "-F", "\t", "-v", "require_companion=0", "-f", str(ORACLE), str(log)], check=True)

            for _ in range(450):
                if "OpenXcom started successfully!" in observe() or proc.poll() is not None:
                    break
                time.sleep(.1)
            if mode == "preview":
                code = proc.wait(timeout=12)
                check(code != 0 and "Video intro not found" in observe(), "negative control mismatch")
                print("EXPECTED_PREVIEW_FAILURE", code)
                return
            time.sleep(1.25)
            healthy()
            first = capture(p / (mode + "-intro.png"))
            if mode == "skip":
                sp.run(["xdotool", "key", "Escape"], check=True)
                time.sleep(1.6)
            else:
                time.sleep(11.25)
            healthy()
            menu = capture(p / (mode + "-menu.png"))
            check(different(first, menu) > 4000, "missing intro transition")
            click(108, 99)
            difficulty = capture(p / (mode + "-new.png"))
            check(different(menu, difficulty) > 4000, "New Game did not respond")
            click(198, 171)
            back = capture(p / (mode + "-back.png"))
            check(different(menu, back) < 2800, "Cancel did not return to menu")
            healthy()
            if mode == "timer":
                click(108, 99)
                click(116, 171)
                placement = capture(p / "new-campaign.png")
                check(different(difficulty, placement) > 4000, "campaign did not advance")
                healthy()
            print("FRESH_MENU_ROUNDTRIP", mode, "pid", proc.pid)
            return first, menu
        finally:
            print("PROFILE_LOG", mode, sha(log) if log.exists() else "absent", proc.poll())
            print(observe()[-5000:])
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except sp.TimeoutExpired:
                    proc.kill()
                    proc.wait()


compare()
run("preview")
timer = run("timer")
skipped = run("skip")
for a, b in zip(timer, skipped):
    check(different(a, b) < 2800, "independent runs diverged")
print("MATCHING_DEFAULT_AND_SKIPPED_MENUS")
