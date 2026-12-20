"""Public Chapter IV ferry choices, native research and cold reload in disposable profiles."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import time
from zipfile import ZipFile

import yaml
from PIL import Image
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
            "-config", str(p / "config"), "-load", filename]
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
            loading = "Loading saved game passed as parameter"
            time.sleep(1.25)
            if loading not in observe():
                command("key", "Escape")
            wait_for(lambda: loading in observe(), "no load request", 12)
            time.sleep(1.8)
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
            if label in ("light", "dark"):
                result = play_ferry(label, p, original=result, out=out, healthy=healthy)
                check(source.read_bytes() == data, "source slot modified by ferry route")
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


P = "STR_SF_CAIRN_"


def ferry_state(data):
    _, state = yaml.safe_load_all(data)
    base, = state["bases"]
    return state, base


def play_ferry(label, p, original, out, healthy):
    initial, old_base = ferry_state(original)
    target = P + label.upper()
    other = P + ("DARK" if label == "light" else "LIGHT")
    event = P + ("PILOT" if label == "light" else "BLACKOUT")
    check(target not in initial["discovered"] and other not in initial["discovered"], "already resolved")
    for pos in [(284, 17), (259, 129), (80, 183)]:
        click(*pos)
    capture(p / (label + "-offers.png"))
    click(155, 58 if label == "light" else 66)
    capture(p / (label + "-allocation.png"))
    for _ in range(4):
        click(201, 106)
    for pos in [(214, 153), (215, 154), (230, 184), (250, 194)]:
        click(*pos)

    def fresh_save():
        healthy()
        if out.exists():
            out.unlink()
        command("key", "F5")
        end = time.monotonic() + 3
        while time.monotonic() < end:
            healthy()
            if out.is_file() and out.stat().st_size:
                time.sleep(.5)
                return out.read_bytes()
            time.sleep(.1)
        return None

    assigned = fresh_save()
    check(assigned is not None, "unable to save assigned project")
    _, assigned_base = ferry_state(assigned)
    projects = [(r["project"], r["assigned"]) for r in assigned_base.get("research", [])]
    check(projects == [(target, 4)], "wrong project or scientist count: " + repr(projects))
    print("FERRY_ASSIGNED", label, projects, sha(assigned))

    # Research completion may interrupt fast-forward. Observe the actual visible
    # screens and attempt only bounded stock UI acknowledgements, then save.
    for attempt in range(6):
        click(305, 146)
        time.sleep(2.0)
        capture(p / (label + "-" + str(attempt) + "-advance.png"))
        click(104, 154)  # ResearchCompleteState OK
        time.sleep(1.0)
        capture(p / (label + "-" + str(attempt) + "-notice.png"))
        click(160, 167)  # Event popup OK
        click(272, 118)  # return to slow geoscape clock
        result = fresh_save()
        if result is None:
            continue
        state, base = ferry_state(result)
        known = set(state["discovered"])
        print("FERRY_OBSERVE", label, attempt, sorted(known-set(initial["discovered"])),
              state.get("generatedEvents", {}).get(event, 0), sha(result))
        if target not in known or not any(row.endswith("eventPopup: " + event) for row in state["geoscapeDebugLog"]):
            continue
        check(known-set(initial["discovered"]) == {target}, "extra or wrong discoveries")
        check(other not in known and state["researchRuleStatus"].get(other) == 2, "nonexclusive route")
        check(state["researchDiary"][:-1] == initial["researchDiary"] and
              state["researchDiary"][-1]["name"] == target, "diary mismatch")
        check(state["generatedEvents"].get(event) == 1 and
              sum(row.endswith("eventPopup: " + event) for row in state["geoscapeDebugLog"]) == 1,
              "reward not exactly once")
        rival_event = P + ("BLACKOUT" if label == "light" else "PILOT")
        check(not state["generatedEvents"].get(rival_event), "rival event fired")
        check(not any(e["name"] == event for e in state.get("geoscapeEvents", [])), "event pending")
        before = {s["id"]: s["name"] for s in old_base["soldiers"]}
        after = {s["id"]: s["name"] for s in base["soldiers"]}
        incoming = {t["soldier"]["id"]: t["soldier"]["name"]
                    for t in base.get("transfers", []) if "soldier" in t}
        check(not set(after) & set(incoming), "duplicate crew")
        combined = after | incoming
        check(all(combined.get(k) == v for k, v in before.items()), "original crew changed")
        check(len(combined) == len(before) + (label == "light"), "wrong ferry crew consequence")
        check(not base.get("research"), "research not settled")
        print("FERRY_CONSEQUENCE", label, target, event, len(before), len(after), len(incoming), sha(result))
        capture(p / (label + "-settled.png"))
        return result
    raise RuntimeError("no settled ferry outcome within bounded attempts")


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
    slots = inputs()
    filename, = [name for name in slots if name.startswith("02")]
    original = slots[filename]
    passed = []
    for label in ("light", "dark"):
        try:
            result = roundtrip(label, filename, original)
            cold = roundtrip(label + "-reopen", "reopen.sav", result)
            print("FERRY_COLD", label, json.dumps(compare(result, cold), sort_keys=True))
            passed.append(label)
        except Exception as exc:
            print("FERRY_FAILED", label, repr(exc))
    check(passed == ["light", "dark"], "incomplete ferry route qualification")
    print("FERRY_ROUTES", passed)


if __name__ == "__main__":
    main()
