"""Paired native stock psi detection experiment; disposable game sandbox only."""
import copy
import os
import re
import shutil
import subprocess as sp
import time
from zipfile import ZipFile

import yaml
from reload import ROOT, STOCK, CONTENT, sha, check, capture, command, click
from direct_replay import main as generate_native_save
from verify_tactical import read
from verify_cold import compare

def prepare(raw):
    # Synthetic copied input, never a production save. Clear serialized visible flags
    # so a later positive cannot be mistaken for retained UI visibility.
    clean = re.sub(rb"(?m)^([ \t]*visible:)[ \t]*true[ \t]*\r?$", rb"\1 false", raw)
    a, b = [list(yaml.safe_load_all(x)) for x in (raw, clean)]
    for docs in (a,b):
        for u in docs[1]["battleGame"]["units"]:
            u.pop("visible", None)
    check(a == b, "fixture modification extended beyond unit visible flags")
    _, units = read(clean)
    check(not any(u.get("visible", False) for u in units.values()), "stale visibility")
    return clean

def in_sector(observer, target):
    x = target["position"][0] - observer["position"][0]
    y = observer["position"][1] - target["position"][1]
    direct = observer["direction"]
    return ((x+y>=0 and y-x>=0), (x>=0 and y>=0), (x+y>=0 and y-x<=0),
            (y<=0 and x>=0), (x+y<=0 and y-x<=0), (x<=0 and y<=0),
            (x+y<=0 and y-x>=0), (y>=0 and x<=0))[direct]

def distance_sq(observer, target):
    return sum((a-b)**2 for a,b in zip(observer["position"][:2], target["position"][:2]))

def candidates(raw, require_eligible=True):
    _, units = read(raw)
    players = [u for u in units.values() if u["faction"] == 0 and u["health"] > 0]
    hostiles = [u for u in units.values() if u["faction"] == 1 and u["health"] > 0]
    check(players and hostiles, "missing observers or targets")
    check(all(u["genUnitArmor"]=="STR_SF_SURVEY_ARMOR" for u in players), "unexpected observer armor")
    check(all(u["genUnitArmor"]=="STR_SF_PROBE_ARMOR" for u in hostiles), "unexpected target armor")
    eligible = {u["id"] for u in hostiles
                if all(distance_sq(p,u)>4 for p in players)
                and any(distance_sq(p,u)<=400 and in_sector(p,u) for p in players)}
    print("GEOMETRY", [(u["id"],u["position"],u["direction"],u["faction"]) for u in units.values()], sorted(eligible))
    if require_eligible:
        check(eligible, "no eligible nonadjacent target in stock facing/range")
    return eligible

def patch_rules(path, psi, mask):
    raw = path.read_text()
    observer = "  - type: STR_SF_SURVEY_ARMOR\n"
    target = "  - type: STR_SF_PROBE_ARMOR\n"
    check(raw.count(observer)==raw.count(target)==1, "unexpected rule anchors")
    check(not any(key + ":" in raw for key in ("visibilityAtDay","visibilityAtDark","psiVision","psiCamouflage","fearImmune")), "unexpected prior sensory rules")
    new = raw.replace(observer, observer + "    visibilityAtDay: 1\n    visibilityAtDark: 1\n    psiVision: " + str(psi) + "\n")
    new = new.replace(target, target + "    psiCamouflage: " + str(mask) + "\n    fearImmune: false\n")
    path.write_text(new)
    a = {x["type"]:x for x in yaml.safe_load(new)["armors"]}
    check(a["STR_SF_SURVEY_ARMOR"]["psiVision"]==psi and a["STR_SF_PROBE_ARMOR"]["psiCamouflage"]==mask, "rule value mismatch")
    print("RULES", psi, mask, sha(path.read_bytes()))

def lane(label, raw, psi, mask):
    p=ROOT/("sensory-"+label)
    (p/"config").mkdir(parents=True)
    with ZipFile(CONTENT) as z: z.extractall(p)
    patch_rules(p/"user/mods/signal-frontier/Ruleset/20-personnel.rul", psi, mask)
    for folder in ("common","standard"):
        shutil.copytree(ROOT/"oxce-src/bin"/folder,p/"data"/folder)
    (p/"config/options.cfg").write_text(
      "options:\n  fullscreen: false\n  musicVolume: 0\n  soundVolume: 0\n  skipNextTurnScreen: true\n  battleNewPreviewPath: 0\n"
      "mods:\n  - id: signal-frontier\n    active: true\n")
    saves=p/"user/signal-frontier"; saves.mkdir(exist_ok=True)
    source=saves/"sensory-input.sav"; source.write_bytes(raw)
    quick=saves/"_quick_.asav"; log=p/"user/openxcom.log"
    check(not log.exists() and not quick.exists(),"unclean profile")
    command("mousemove",3,3)
    argv=[str(STOCK),"-data",str(p/"data"),"-user",str(p/"user"),"-config",str(p/"config")]
    with (p/"console.txt").open("w") as console:
        proc=sp.Popen(argv,cwd=p,env=dict(os.environ,SDL_AUDIODRIVER="dummy"),stdout=console,stderr=sp.STDOUT)
        def observe():
            return log.read_text(errors="replace") if log.exists() else ""
        def healthy():
            check(proc.poll() is None,"process exited")
            check(not any(bad in observe() for bad in ("[FATAL]","[ERROR]","cutscene definition empty")),"stock log error")
        def wait(ready,reason,seconds=12):
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                healthy()
                if ready(): return
                time.sleep(.1)
            raise RuntimeError(reason)
        try:
            print("SENSOR_PROCESS",label,proc.pid,sha(raw))
            wait(lambda:"OpenXcom started successfully!" in observe(),"no startup",18)
            time.sleep(1.25)
            command("key","Escape");time.sleep(1.6)
            click(109,128); click(100,46); time.sleep(3)
            healthy()
            command("key","F5")
            wait(lambda:quick.is_file() and quick.stat().st_size>0,"no fresh tactical quicksave",9)
            time.sleep(.8);healthy()
            result=quick.read_bytes(); (p/"witness.sav").write_bytes(result)
            check(source.read_bytes()==raw,"input changed")
            retained=compare(raw,result)
            _, units=read(result)
            _, before=read(raw)
            check(all(units[i]["genUnitArmor"]==u["genUnitArmor"] and units[i]["genUnitType"]==u["genUnitType"] for i,u in before.items()),"identity changed")
            # This flag is aggregate faction discovery, not individual observer visibility.
            visible={i for i,u in units.items() if u["faction"]==1 and u.get("visible",False)}
            print("SENSOR_WITNESS",label,sha(result),retained,sorted(visible))
            capture(p/(label+"-battle.png")); healthy()
            return visible
        except Exception:
            print("NATIVE_FAILURE",label,observe()[-5000:])
            capture(p/(label+"-failure.png"))
            raise
        finally:
            print("SENSOR_LOG",label,sha(observe().encode()),proc.poll())
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=3)
                except sp.TimeoutExpired:
                    proc.kill();proc.wait()

def verify(eligible, base, on, masked, repeat):
    check(not (eligible & base), "ordinary vision negative control detects eligible target")
    check(eligible <= on, "enabled psi vision misses eligible target")
    check(not (eligible & masked), "psi camouflage negative control detects eligible target")
    check(on==repeat,"enabled repeat differs")
    return sorted(eligible)

def main():
    # Bounded rejection sampling by geometry ONLY, before any treatment lane.
    # Each candidate is a genuine untouched first-turn F5 from a fresh profile.
    eligible = set()
    for i in range(3):
        original = generate_native_save(seed_only=True, profile_name=f"sensory-seed-{i}")
        raw = prepare(original)
        print("SYNTHETIC_COPIED_INPUT", i, sha(original), sha(raw))
        eligible = candidates(raw, require_eligible=False)
        if eligible:
            break
        print("SEED_GEOMETRY_REJECTED", i)
    check(eligible, "no eligible nonadjacent target in 3 fresh pre-turn seeds")
    base=lane("off",raw,0,0)
    on=lane("on",raw,20,0)
    masked=lane("masked",raw,20,1)
    repeat=lane("repeat",raw,20,0)
    print("SENSORY_PSI_RANGE_PASS",verify(eligible,base,on,masked,repeat),
          "direct sandbox faction aggregate; no individual rendering, equipment progression or audio claim")

if __name__=="__main__": main()


