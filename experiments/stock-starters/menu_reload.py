"""Public Chapter IV interactive menu load and F5 round trips in disposable profiles."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import time
from zipfile import ZipFile

from PIL import Image, ImageChops
from check_starter_state import compare

ROOT = Path(os.environ["RUNNER_TEMP"])
STOCK = ROOT / "oxce-build/bin/openxcom"
CONTENT = ROOT / "build/signal-frontier-source.zip"
STARTERS = ROOT / "starters.zip"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def capture(path):
    sp.run(["scrot", "-o", str(path)], check=True)
    screen = Image.open(path).convert("RGB")
    check(screen.size == (640, 400), "unexpected dimensions")
    screen.save(path, optimize=True)
    png = path.read_bytes()
    print("CAPTURE", path.name, sha(png), len(png))
    data = base64.b64encode(png).decode()
    for i in range(0, len(data), 3200):
        print("FRAME", path.name, i, data[i:i+3200])
    return screen


def command(*args):
    sp.run(["xdotool", *map(str, args)], check=True)


def click(x, y):
    command("mousemove", 2*x+1, 2*y+1, "sleep", "0.12", "mousedown", 1,
            "sleep", "0.1", "mouseup", 1)
    time.sleep(0.9)


def roundtrip(label, filename, data):
    p = ROOT / label
    (p / "config").mkdir(parents=True)
    with ZipFile(CONTENT) as archive:
        archive.extractall(p)
    for folder in ("common", "standard"):
        shutil.copytree(ROOT / "oxce-src/bin" / folder, p / "data" / folder)
    (p / "config/options.cfg").write_text(
        "options:\n  fullscreen: false\n  musicVolume: 0\n  soundVolume: 0\n"
        "mods:\n  - id: signal-frontier\n    active: true\n")
    saves = p / "user/signal-frontier"
    saves.mkdir(exist_ok=True)
    source = saves / filename
    source.write_bytes(data)
    out = saves / "_quick_.asav"
    log = p / "user/openxcom.log"
    check(not log.exists() and not out.exists(), "profile not clean")
    command("mousemove", 3, 3)
    argv = [str(STOCK), "-data", str(p / "data"), "-user", str(p / "user"),
            "-config", str(p / "config")]
    with (p / "console.txt").open("w") as console:
        proc = sp.Popen(argv, cwd=p, env=dict(os.environ, SDL_AUDIODRIVER="dummy"),
                        stdout=console, stderr=sp.STDOUT)
        try:
            def observe():
                return log.read_text(errors="replace") if log.exists() else ""

            def healthy():
                check(proc.poll() is None, "early process exit")
                check(not any(bad in observe() for bad in ("[FATAL]", "[ERROR]", "cutscene definition empty")),
                      "stock log error")

            def wait_for(ready, reason, seconds):
                end = time.monotonic() + seconds
                while time.monotonic() < end:
                    healthy()
                    if ready():
                        return
                    time.sleep(.1)
                raise RuntimeError(reason)

            print("PROCESS", label, proc.pid, filename, sha(data))
            wait_for(lambda: "OpenXcom started successfully!" in observe(), "no startup", 15)
            time.sleep(1.25)
            command("key", "Escape")
            time.sleep(1.8)
            menu = capture(p / (label + "-menu.png"))
            click(109, 128)
            listing = capture(p / (label + "-listing.png"))
            check(sum(px != (0, 0, 0) for px in ImageChops.difference(menu, listing).getdata()) > 4000,
                  "Load Game menu did not change")
            # Only one original slot exists in each fresh profile.
            # Stock ListGamesState positions the first row at logical y=42.
            click(100, 46)
            time.sleep(2.0)
            loaded = capture(p / (label + "-loaded.png"))
            check(sum(px != (0, 0, 0) for px in ImageChops.difference(listing, loaded).getdata()) > 4000,
                  "save selection did not change screen")
            check("Loading saved game passed as parameter" not in observe(), "CLI load path used")
            print("INTERACTIVE_LOAD", label, filename)
            healthy()
            check(not out.exists(), "unexpected prior F5")
            command("key", "F5")
            wait_for(lambda: out.is_file() and out.stat().st_size > 0, "missing fresh quicksave", 7)
            time.sleep(0.7)
            healthy()
            check(source.read_bytes() == data, "source slot modified")
            result = out.read_bytes()
            check(result.startswith(b"name: _quick_.asav"), "unexpected quicksave header")
            print("FRESH_F5", label, sha(result), len(result))
            if label.endswith("-reopen"):
                capture(p / (label + ".png"))
            healthy()
            return result
        except Exception:
            print("NATIVE_FAILURE", label, observe()[-1700:])
            capture(p / (label + "-failure.png"))
            raise
        finally:
            print("LOG", label, sha(observe().encode()), proc.poll())
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except sp.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def inspect_projects(p):
    # Independent observation only. A reviewer must inspect the offer list.
    for name, pos in (("base", (284, 17)), ("research", (259, 129)), ("projects", (80, 183))):
        click(*pos)
        capture(p / ("02-" + name + ".png"))


def inputs():
    check(sha(CONTENT.read_bytes()) == "c4bd4d9f42c1989690598b49201354baec9d44f27817ec26c03176da5128af70",
          "wrong game")
    check(sha(STARTERS.read_bytes()) == "acd1be16f64d385974577590552aed4413b77a3478a070a4f6e547542791478e",
          "wrong starter archive")
    with ZipFile(STARTERS) as z:
        slots = {name: z.read(name) for name in z.namelist() if name.endswith(".sav")}
    check(sorted(name[:2] for name in slots) == ["01", "02", "03", "04"], "slot count")
    for filename, original in slots.items():
        check(Path(filename).name == filename, "bad slot name")
        try:
            compare(original, next(d for d in slots.values() if d != original))
        except ValueError:
            pass
        else:
            raise RuntimeError("comparator accepted the wrong starter")
        print("BASELINE", filename, sha(original), json.dumps(compare(original, original), sort_keys=True))
    return slots


def main():
    passed = []
    for filename, original in sorted(inputs().items()):
        slot = filename[:2]
        try:
            first = roundtrip(slot + "-first", filename, original)
            second = roundtrip(slot + "-reopen", "reopen.sav", first)
            for tag, a, b in (("first", original, first), ("reopen", first, second),
                              ("both", original, second)):
                print("RETENTION", slot, tag, json.dumps(compare(a, b), sort_keys=True))
            passed.append(slot)
        except Exception as exc:
            print("FAILED_SLOT", slot, repr(exc))
    print("INTERACTIVE_MENU_RELOAD_SLOTS", passed)
    check(passed == ["01", "02", "03", "04"], "incomplete cold reload")


if __name__ == "__main__":
    main()
