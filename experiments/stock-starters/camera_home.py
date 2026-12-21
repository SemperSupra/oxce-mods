"""One-base rendered camera home witness; only existing public synthetic fixtures.

Game, source profiles, logs, screenshots and save bytes remain runner-local.
The public receipt contains fixed predicates, input/output SHA256s and sizes.
"""
import hashlib
import math
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess as sp
import sys
import tempfile
import time
from zipfile import ZipFile

import yaml
from PIL import Image, ImageChops

CONTENT_SHA = "c4bd4d9f42c1989690598b49201354baec9d44f27817ec26c03176da5128af70"
STARTERS_SHA = "acd1be16f64d385974577590552aed4413b77a3478a070a4f6e547542791478e"
FIXTURE_NAME = "01 - At the ferry.sav"
COMPARATOR_BLOB = "79ab5927421c7c0ab6682b65b15b70b46b09fd43"
CAMERA_TOL = 1e-6
DISPLACE_MIN = 1e-2
QUICKNAME = "_quick_.asav"


class GateError(Exception):
    pass


def check(ok, reason):
    if not ok:
        raise GateError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob_sha(data):
    return hashlib.sha1(("blob %d\0" % len(data)).encode() + data).hexdigest()


def receipt(label, data):
    print("DIGEST", label, sha(data), len(data), flush=True)


def numeric(value):
    check(type(value) in (float, int) and math.isfinite(value), "camera-not-finite")
    return float(value)


def camera(data):
    """Read exactly two save documents, finite numeric camera and one named base."""
    try:
        h, s = yaml.safe_load_all(data)
        check(h["version"] == "Extended 8.6.5", "wrong-engine")
        check(h["mods"] == ["signal-frontier ver: 0.1.0"], "wrong-master")
        check(s["end"] == 0 and not s.get("battleGame"), "not-geoscape")
        b, = s["bases"]
        check(isinstance(b["name"], str) and b["name"].strip(), "unnamed-hq")
        zoom = s["globeZoom"]
        check(type(zoom) is int and zoom >= 0, "invalid-zoom")
        return (numeric(s["globeLon"]), numeric(s["globeLat"]), zoom,
                numeric(b["lon"]), numeric(b["lat"]))
    except (ValueError, KeyError, TypeError, yaml.YAMLError):
        # Do not expose save content or parser context in a public log.
        raise GateError("invalid-save-shape") from None


def lon_difference(a, b):
    return abs(math.remainder(a - b, 2 * math.pi))


def same_hq(a, b):
    check(lon_difference(a[3], b[3]) <= CAMERA_TOL and
          abs(a[4] - b[4]) <= CAMERA_TOL, "hq-moved")


def require_displaced(before, after):
    same_hq(before, after)
    check(after[2] > 0, "zoom-is-minimum")
    check(lon_difference(after[0], before[0]) > DISPLACE_MIN and
          abs(after[1] - before[1]) > DISPLACE_MIN, "both-axes-did-not-move")
    check(max(lon_difference(after[0], after[3]),
              abs(after[1] - after[4])) > DISPLACE_MIN, "not-away-from-hq")


def require_home(displaced, after):
    same_hq(displaced, after)
    check(displaced[2] > 0, "nonminimum-zoom-not-established")
    check(after[2] == displaced[2], "home-reset-hq-zoom")
    check(lon_difference(after[0], after[3]) <= CAMERA_TOL and
          abs(after[1] - after[4]) <= CAMERA_TOL, "not-centered-on-hq")


def require_same_camera(before, after):
    same_hq(before, after)
    check(lon_difference(before[0], after[0]) <= CAMERA_TOL and
          abs(before[1] - after[1]) <= CAMERA_TOL and
          before[2] == after[2], "camera-drift-or-reload-mismatch")


def visible_change(a, b, region=None, threshold=4000):
    check(a.size == b.size == (640, 400), "not-640x400-display")
    if region:
        a, b = a.crop(region), b.crop(region)
    changed = sum(px != (0, 0, 0) for px in ImageChops.difference(a, b).getdata())
    check(changed > threshold, "no-rendered-transition")


def command(*args):
    sp.run(["xdotool", *map(str, args)], check=True,
           stdout=sp.DEVNULL, stderr=sp.DEVNULL)


def click(x, y, button=1, hold=.10):
    # Original 320x200 logical display at the explicitly configured 2x scale.
    command("mousemove", 2*x+1, 2*y+1, "sleep", "0.12", "mousedown", button,
            "sleep", str(hold), "mouseup", button)
    time.sleep(.9)


def capture(p, label):
    path = p / (label + ".png")
    sp.run(["scrot", "-o", str(path)], check=True,
           stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    with Image.open(path) as image:
        screen = image.convert("RGB")
    check(screen.size == (640, 400), "not-640x400-display")
    receipt("frame-" + label, path.read_bytes())
    return screen


def extract_pinned(content, p):
    with ZipFile(content) as z:
        names = z.namelist()
        check(len(names) == len(set(names)), "duplicate-content-entry")
        for name in names:
            parts = PurePosixPath(name)
            check(not parts.is_absolute() and ".." not in parts.parts and
                  "\\" not in name, "unsafe-content-path")
        z.extractall(p)


def run_profile(p, label, name, data, source_root, binary, content, comparator,
                first):
    p.mkdir()
    (p / "config").mkdir()
    extract_pinned(content, p)
    for folder in ("common", "standard"):
        shutil.copytree(source_root / "bin" / folder, p / "data" / folder)
    (p / "config/options.cfg").write_text(
        "options:\n  fullscreen: false\n  displayWidth: 640\n  displayHeight: 400\n"
        "  musicVolume: 0\n  soundVolume: 0\n"
        "mods:\n  - id: signal-frontier\n    active: true\n")
    saves = p / "user/signal-frontier"
    saves.mkdir(exist_ok=True)
    source = saves / name
    check(not source.exists(), "source-slot-already-present")
    source.write_bytes(data)
    out = saves / QUICKNAME
    log = p / "user/openxcom.log"
    check(not log.exists() and not out.exists(), "not-clean-profile")
    command("mousemove", 3, 3)
    argv = [str(binary), "-data", str(p / "data"), "-user", str(p / "user"),
            "-config", str(p / "config")]
    with (p / "console.txt").open("w") as console:
        proc = sp.Popen(argv, cwd=p, env=dict(os.environ, SDL_AUDIODRIVER="dummy"),
                        stdout=console, stderr=sp.STDOUT)

        def observe():
            return log.read_text(errors="replace") if log.exists() else ""

        def healthy():
            check(proc.poll() is None, "early-process-exit")
            check(not any(bad in observe() for bad in
                          ("[FATAL]", "[ERROR]", "cutscene definition empty")),
                  "engine-log-error")

        def wait_for(ready, reason, duration):
            end = time.monotonic() + duration
            while time.monotonic() < end:
                healthy()
                if ready():
                    return
                time.sleep(.1)
            raise GateError(reason)

        def fresh(tag):
            healthy()
            # Remove the preceding quicksave only in this test's disposable
            # profile; establish absence before every real F5.
            if out.exists():
                out.unlink()
            check(not out.exists(), "prior-quicksave-still-present")
            command("key", "F5")
            wait_for(lambda: out.is_file() and out.stat().st_size > 0,
                     "missing-fresh-quicksave", 8)
            time.sleep(.7)
            healthy()
            result = out.read_bytes()
            time.sleep(.2)
            check(out.read_bytes() == result, "quicksave-not-stable")
            check(result.startswith(b"name: _quick_.asav"), "wrong-quicksave-header")
            check(source.read_bytes() == data, "source-slot-modified")
            camera(result)
            try:
                business = comparator(data, result)
            except Exception:
                raise GateError("business-state-retention-failed") from None
            receipt(label + "-" + tag, result)
            print("PASS", label + "-" + tag + "-campaign-retained",
                  business["state_sha256"], flush=True)
            return result

        try:
            wait_for(lambda: "OpenXcom started successfully!" in observe(),
                     "no-startup", 15)
            time.sleep(1.25)
            command("key", "Escape")
            time.sleep(1.8)
            menu = capture(p, label + "-menu")
            click(109, 128)
            listing = capture(p, label + "-listing")
            visible_change(menu, listing)
            click(100, 46)
            time.sleep(2.0)
            loaded = capture(p, label + "-loaded")
            visible_change(listing, loaded)
            check("Loading saved game passed as parameter" not in observe(),
                  "cli-load-path-used")
            print("PASS", label + "-interactive-menu-load", flush=True)
            original = fresh("baseline")
            if not first:
                require_same_camera(camera(data), camera(original))
                print("PASS", "cold-reopen-camera", flush=True)
                return original
            baseline = camera(original)
            # Candidate source locates controls in the right-hand panel.
            # Right-click Zoom In sets maximum; hold separate arrow surfaces.
            click(306, 167, button=3)
            click(265, 181, hold=1.1)
            click(277, 168, hold=1.1)
            displaced_frame = capture(p, "away")
            moved = fresh("displaced")
            displaced = camera(moved)
            require_displaced(baseline, displaced)
            print("PASS", "both-axes-displaced-nonminimum-zoom", flush=True)
            # Home is the new central H TextButton, not keyboard or native API.
            click(276, 181)
            home_frame = capture(p, "home")
            home = fresh("home")
            home_state = camera(home)
            require_home(displaced, home_state)
            # Confirm a real rendered transition on the globe, excluding sidebar.
            visible_change(displaced_frame, home_frame, (0, 0, 512, 400), threshold=1000)
            print("PASS", "rendered-home-hq-centered-zoom-retained", flush=True)
            time.sleep(2)
            waited = fresh("settled")
            require_same_camera(home_state, camera(waited))
            capture(p, "settled")
            print("PASS", "no-post-home-camera-drift", flush=True)
            return home
        finally:
            # Always release any inputs and terminate the isolated process.
            try:
                command("mouseup", 1, "mouseup", 3, "keyup", "Left", "keyup", "Up")
            except Exception:
                pass
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except sp.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            receipt(label + "-engine-log", log.read_bytes() if log.exists() else b"")
            receipt(label + "-console", (p / "console.txt").read_bytes())
            print("PROCESS_EXIT", label, proc.returncode, flush=True)


def execute():
    root = Path(os.environ["RUNNER_TEMP"]).resolve()
    src = root / "oxce-src"
    binary = root / "oxce-build/bin/openxcom"
    content = root / "build/signal-frontier-source.zip"
    starters = root / "starters.zip"
    check(binary.is_file() and os.access(binary, os.X_OK), "candidate-not-built")
    receipt("candidate-native-binary", binary.read_bytes())
    content_bytes = content.read_bytes()
    starter_bytes = starters.read_bytes()
    check(sha(content_bytes) == CONTENT_SHA, "wrong-original-content")
    check(sha(starter_bytes) == STARTERS_SHA, "wrong-starter-archive")
    receipt("public-original-content", content_bytes)
    receipt("public-starter-archive", starter_bytes)
    comparator_dir = root / "sf-fixture/experiments/stock-starters"
    cmp_bytes = (comparator_dir / "check_starter_state.py").read_bytes()
    check(blob_sha(cmp_bytes) == COMPARATOR_BLOB, "wrong-retention-comparator")
    sys.path.insert(0, str(comparator_dir))
    from check_starter_state import compare
    with ZipFile(starters) as z:
        slots = [n for n in z.namelist() if n.endswith(".sav")]
        check(sorted(n[:2] for n in slots) == ["01", "02", "03", "04"] and
              len(slots) == 4 and FIXTURE_NAME in slots,
              "unexpected-starter-list")
        data = z.read(FIXTURE_NAME)
    check(camera(data), "not-single-hq-fixture")
    receipt("public-single-base-input", data)
    with tempfile.TemporaryDirectory(prefix="camera-home-", dir=root) as scratch:
        path = Path(scratch)
        at_home = run_profile(path / "first", "first", FIXTURE_NAME, data,
                              src, binary, content, compare, first=True)
        reopened = run_profile(path / "cold", "cold", "reopen.sav", at_home,
                               src, binary, content, compare, first=False)
        require_same_camera(camera(at_home), camera(reopened))
    print("PASS A07_RENDERED_SINGLE_BASE_ONLY", flush=True)
    print("NOT_RUN_MULTI_BASE_PRE_BASE_TWO_AXES_ACTIVE_DOGFIGHT_MOBILE", flush=True)


def self_test():
    # Entirely fictional numeric predicates; no engine or real save.
    def sample(lon, lat, zoom, hq_lon=1.0, hq_lat=.4):
        h = {"version": "Extended 8.6.5", "mods": ["signal-frontier ver: 0.1.0"]}
        s = {"end": 0, "bases": [{"name": "Fictional", "lon": hq_lon, "lat": hq_lat}],
             "globeLon": lon, "globeLat": lat, "globeZoom": zoom}
        return yaml.safe_dump_all([h, s]).encode()

    initial = camera(sample(1.0, .4, 1))
    displaced = camera(sample(1.8, .7, 3))
    home = camera(sample(1.0 + 2*math.pi, .4, 3))
    require_displaced(initial, displaced)
    require_home(displaced, home)
    require_same_camera(home, camera(sample(1.0, .4, 3)))
    negatives = [
        lambda: require_displaced(initial, camera(sample(1.0, .7, 3))),
        lambda: require_displaced(initial, camera(sample(1.8, .7, 0))),
        lambda: require_home(displaced, camera(sample(1.001, .4, 3))),
        lambda: require_home(displaced, camera(sample(1.0, .401, 3))),
        lambda: require_home(displaced, camera(sample(1.0, .4, 0))),
        lambda: require_home(displaced, camera(sample(1.1, .4, 3, 1.1))),
        lambda: require_same_camera(home, camera(sample(1.0, .5, 3))),
        lambda: camera(sample(float("nan"), .4, 3)),
        lambda: camera(sample(1.0, .4, True)),
        lambda: camera(b"invalid"),
    ]
    n = 0
    for test in negatives:
        try:
            test()
        except GateError:
            n += 1
        else:
            raise GateError("negative-predicate-accepted")
    a = Image.new("RGB", (640, 400), "black")
    b = Image.new("RGB", (640, 400), "white")
    visible_change(a, b)
    try:
        visible_change(a, a)
    except GateError:
        n += 1
    else:
        raise GateError("unchanged-render-accepted")
    print("PASS fictional-camera-controls", n, "negative-cases; actual-render-NOT_RUN")


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--self-test"]:
            self_test()
        elif not sys.argv[1:]:
            execute()
        else:
            raise GateError("unknown-arguments")
    except GateError as exc:
        # GateError text is only a fixed token from this file.
        print("FAIL", str(exc), flush=True)
        sys.exit(1)
    except Exception as exc:
        print("FAIL unexpected-" + type(exc).__name__, flush=True)
        sys.exit(1)
