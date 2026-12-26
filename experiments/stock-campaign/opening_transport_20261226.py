"""Cold continuation only from previously observed original stock opening save."""
import json, os, shutil, subprocess as sp, time
from pathlib import Path
from zipfile import ZipFile
from PIL import Image, ImageOps
import yaml
from reload import ROOT, STOCK, sha, check, capture, command, click
from verify_campaign import inspect, progress

EXPECTED_GAME="164e0f1a22df57b39e4e6163629887dbbdf2fdc109ada91d7e0d4abca6110187"
EXPECTED_SEED="0a0697da015a58f5562fb015b71080e6e47d5a5b8145e598aea4b37fa58cbf75"
def main():
    content=ROOT/"build-duration/signal-frontier-source.zip"
    check(sha(content.read_bytes())==EXPECTED_GAME,"candidate hash changed")
    candidates=list((ROOT/"p0seed").rglob("opening-retained-0.sav"))
    check(len(candidates)==1,"missing or ambiguous genuine P0 save")
    seed=candidates[0].read_bytes()
    check(sha(seed)==EXPECTED_SEED,"P0 genuine save hash changed")
    original=inspect(seed); site,=original["opening_detected"]
    p=ROOT/"campaign-opening"
    (p/"config").mkdir(parents=True)
    with ZipFile(content) as z: z.extractall(p)
    for folder in ("common","standard"):
        shutil.copytree(ROOT/"oxce-src/bin"/folder,p/"data"/folder)
    (p/"config/options.cfg").write_text("options:\n  fullscreen: false\n  musicVolume: 0\n  soundVolume: 0\n  customInitialBase: false\nmods:\n  - id: signal-frontier\n    active: true\n")
    saves=p/"user/signal-frontier"; saves.mkdir(exist_ok=True)
    slot=saves/"p0-observed.sav"; slot.write_bytes(seed)
    quick=saves/"_quick_.asav"; log=p/"user/openxcom.log"
    command("mousemove",3,3)
    argv=[str(STOCK),"-data",str(p/"data"),"-user",str(p/"user"),"-config",str(p/"config"),"-load",slot.name]
    with (p/"console.txt").open("w") as console:
        proc=sp.Popen(argv,cwd=p,env=dict(os.environ,SDL_AUDIODRIVER="dummy"),stdout=console,stderr=sp.STDOUT)
        def observe():
            return log.read_text(errors="replace") if log.exists() else ""
        def healthy():
            check(proc.poll() is None,"early process exit")
            check(not any(bad in observe() for bad in ("[FATAL]","[ERROR]")),"stock log error")
        def wait(ready,reason,limit=12):
            end=time.monotonic()+limit
            while time.monotonic()<end:
                healthy()
                if ready(): return
                time.sleep(.1)
            raise RuntimeError(reason)
        def frame(name):
            path=p/(name+".png"); capture(path); healthy(); return path
        def ocr(path,box=None):
            src=Image.open(path).convert("L")
            if box is not None: src=src.crop(box)
            src=ImageOps.autocontrast(src).resize((src.width*4,src.height*4),Image.Resampling.NEAREST)
            dest=path.with_suffix(".ocr.png"); src.save(dest)
            words=sp.check_output(["tesseract",str(dest),"stdout","--psm","6" if box is not None else "11"],stderr=sp.DEVNULL,text=True).upper()
            print("OCR",path.name,repr(words))
            return words
        def f5(label,required=True):
            check(not quick.exists(),"stale quicksave")
            command("key","F5")
            try: wait(lambda:quick.is_file() and quick.stat().st_size>0,"missing fresh F5 "+label,4)
            except RuntimeError as err:
                if required or str(err)!="missing fresh F5 "+label: raise
                frame(label+"-blocked")
                return None
            time.sleep(.6); healthy()
            raw=quick.read_bytes(); (p/(label+".sav")).write_bytes(raw); quick.unlink()
            check(raw.startswith(b"name: _quick_.asav"),"unexpected fresh F5 header")
            print("FRESH_NATIVE_SAVE",label,sha(raw),len(raw))
            return raw
        try:
            wait(lambda:"OpenXcom started successfully!" in observe(),"no startup",18)
            wait(lambda:"Loading saved game passed as parameter" in observe(),"no cold load request",15)
            time.sleep(1.7)
            frame("cold-opening")
            cold=f5("cold-opening")
            new=progress(original,inspect(cold)); check(any(x["id"]==site["id"] and (x["secondsRemaining"] or 0)>0 for x in new["opening_detected"]),"opening not retained after cold reload")
            print("PASS_NATIVE_COLD_RELOAD_SAME_OPENING",json.dumps(new,sort_keys=True))
            # Prior actual camera projection and current saved base/site are adjacent.
            # Intercept->single craft->target chooser ordered base then mission site.
            command("key","i"); time.sleep(.7); a=ocr(frame("intercept-menu"))
            check("RESPOND" in a or "RESPONSE" in a,"intercept screen not recognized")
            click(60,82); frame("select-destination")
            click(162,102); options=frame("destination-options"); a=ocr(options,(140,204,315,235))
            check("SIGNAL" in a and "ANOMAL" in a,"opening target second row not visually recognized")
            click(128,110)
            a=ocr(frame("confirm-destination"),(24,144,488,208))
            check("SIGNAL" in a and "ANOMAL" in a and ("TARGET" in a or "TRAGET" in a),"opening target confirmation not recognized")
            # Fast click and immediate F5 attempts capture actual destination before landing.
            command("mousemove",187,221,"click","1","sleep","0.05")
            travel=f5("in-transit",required=False)
            if travel is not None:
                _,state=yaml.safe_load_all(travel)
                craft,=state["bases"][0]["crafts"]
                dest=craft.get("dest") or {}
                check(dest.get("type")=="STR_TERROR_SITE" and dest.get("id")==site["id"],"wrong actual craft destination")
                print("PASS_NATIVE_TRANSPORT_TARGET",json.dumps(dest,sort_keys=True))
            # Near-anchor responder should arrive soon at slow speed.
            for attempt in range(5):
                time.sleep(1.5)
                a=ocr(frame("landing-check-"+str(attempt)),(50,80,462,240))
                if ("LAND" in a or "LANO" in a) and ("SIGNAL" in a or "ANOMAL" in a):
                    print("WITNESS_NATIVE_LANDING_PROMPT")
                    command("key","Return"); time.sleep(1.5); break
            else:
                raise RuntimeError("no recognized landing prompt")
            a=ocr(frame("mission-briefing"))
            check("OK" in a or "RELAY" in a or "SIGNAL" in a,"briefing not recognized")
            command("key","Return"); time.sleep(1.8); frame("mission-inventory")
            command("key","Escape"); time.sleep(2); frame("mission-battlescape")
            tactical=f5("tactical-opening",required=False)
            if tactical is None:
                command("key","Return"); time.sleep(1.3); frame("mission-battlescape-retry")
                tactical=f5("tactical-opening-retry")
            h,state=yaml.safe_load_all(tactical)
            battle=state.get("battleGame") or {}
            check(h["version"]=="Extended 8.6.5" and h["mods"]==["signal-frontier ver: 0.1.0"],"wrong stock or original master")
            check(battle.get("missionType")=="STR_SF_RELAY","wrong generated tactical mission")
            units=battle.get("units") or []
            check(len(units)>=7,"expected four-player/three-contact tactical units not observed")
            craft,=state["bases"][0]["crafts"]
            check(craft.get("inBattlescape") is True,"campaign responder not in actual tactical")
            check(any(x.get("id")==site["id"] and x.get("inBattlescape") is True for x in state.get("missionSites",[])),"campaign site not in actual tactical")
            print("PASS_NATIVE_CAMPAIGN_OPENING_TACTICAL_ENTRY",json.dumps({"mission":battle.get("missionType"),"units":len(units),"site":site["id"]}))
            check(slot.read_bytes()==seed,"source cold slot modified")
        except Exception:
            print("NATIVE_FAILURE",observe()[-5000:]); capture(p/"failure.png"); raise
        finally:
            print("LOG",sha(observe().encode()),proc.poll())
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=3)
                except sp.TimeoutExpired: proc.kill();proc.wait()
if __name__=="__main__": main()
