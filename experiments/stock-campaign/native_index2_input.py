"""Paired native input/state qualification of the exact public index-2 trial."""
import json, os, subprocess as sp, time, shutil
import yaml
from PIL import Image, ImageChops
import native_av_wall as av

root=av.ROOT
packages={"old":(root/"baseline-build/signal-frontier-source.zip","46ddcbebf7bb5e21f1921bf3b378d6b2a09a5aeb334ddad1b61817e07d6fd0a0"),"ramp":(root/"build/signal-frontier-source.zip","985c8d83f1f4fa081a3e4dffc7bf0749b5ec110c4e607029f1a9118c6f7050bd")}
results={}
def need(condition,message): av.require(condition,message)
def move(x,y): av.command("mousemove",2*x+1,2*y+1);time.sleep(.35)
def snap(label,step,park=True):
    if park: move(315,190)
    av.capture(label+"-"+step)
def crop(label,step,box):
    return Image.open(av.EVIDENCE/(label+"-"+step+".png")).convert("RGB").crop(tuple(i*2 for i in box))
def different(label,a,b,box):
    return ImageChops.difference(crop(label,a,box),crop(label,b,box)).getbbox() is not None
def cfg(saves):
    path=saves/"battle.cfg"
    need(path.is_file(),"missing native battle.cfg")
    data=yaml.safe_load(path.read_text())
    return {k:data[k] for k in ("mission","craft","darkness","terrain","globeTexture","alienRace","difficulty","alienTech")}
def run(label,package,pin):
    av.CONTENT=package
    need(av.sha(package)==pin,"package pin mismatch")
    p,saves,argv=av.profile("index2-"+label,0)
    log=p/"user/openxcom.log"
    checks={}
    def check(name,value):
        checks[name]=bool(value)
        need(value,name)
    with (av.EVIDENCE/(label+"-console.txt")).open("w") as con:
        proc=sp.Popen(argv,cwd=p,env=dict(os.environ,SDL_AUDIODRIVER="dummy"),stdout=con,stderr=sp.STDOUT)
        try:
            end=time.monotonic()+25
            while time.monotonic()<end:
                need(proc.poll() is None,"stock terminated")
                if log.exists() and "OpenXcom started successfully!" in log.read_text(errors="replace"):break
                time.sleep(.2)
            else:raise RuntimeError("stock startup absent")
            time.sleep(1.25);av.command("key","Escape");time.sleep(1.6)
            snap(label,"menu");av.click(210,100);snap(label,"setup")
            move(304,34);av.command("mousedown",1);time.sleep(.35);snap(label,"pressed",False)
            av.command("mouseup",1);time.sleep(.6);snap(label,"open")
            check("popup_visible",different(label,"setup","open",(98,43,310,70)))
            move(160,56);snap(label,"hover-second",False)
            check("hover_visible",different(label,"open","hover-second",(100,51,290,61)))
            av.click(160,56);snap(label,"selected-second")
            check("selection_visible",different(label,"setup","selected-second",(100,28,292,40)))
            av.click(304,34);snap(label,"reopen")
            av.click(12,82);snap(label,"outside-dismiss")
            check("dismiss_preserves_selection",not different(label,"selected-second","outside-dismiss",(98,26,312,42)))
            av.click(290,101);snap(label,"difficulty-open")
            av.click(235,124);snap(label,"difficulty-second")
            check("difficulty_selection_visible",different(label,"outside-dismiss","difficulty-second",(178,93,298,109)))
            # Native slider: drag to right boundary, then release and move pointer away.
            move(35,100);av.command("mousedown",1,"mousemove",271,201,"sleep","0.3");snap(label,"slider-held",False)
            av.command("mouseup",1);move(55,100);snap(label,"slider-released")
            check("slider_moves",different(label,"difficulty-second","slider-released",(22,93,142,109)))
            # Blank terrain area is inapplicable on the initial single-terrain mission.
            snap(label,"before-inapplicable");av.click(80,131);snap(label,"after-inapplicable")
            check("inapplicable_no_change",not different(label,"before-inapplicable","after-inapplicable",(5,25,312,174)))
            av.command("key","F11");time.sleep(.5);snap(label,"toggle-visible")
            av.click(260,16);snap(label,"toggle-on")
            check("toggle_state_visible",different(label,"toggle-visible","toggle-on",(212,8,312,24)))
            av.click(260,16);snap(label,"toggle-off")
            check("toggle_restored",not different(label,"toggle-visible","toggle-off",(212,8,312,24)))
            av.command("key","Escape");time.sleep(1.0);snap(label,"key-cancel")
            check("keyboard_cancel_to_menu",not different(label,"menu","key-cancel",(0,0,320,185)))
            values=cfg(saves);results[label]["cancel_config"]=values
            shutil.copyfile(saves/"battle.cfg",av.EVIDENCE/(label+"-cancel-battle.cfg"))
            check("native_mission_second",values["mission"]==1)
            check("native_difficulty_second",values["difficulty"]==1)
            check("native_slider_max",values["darkness"]==15)
            check("native_hidden_terrain_unchanged",values["terrain"]==0)
            av.click(210,100);snap(label,"reentered")
            check("reentry_persists_mission",not different(label,"selected-second","reentered",(98,26,312,42)))
            check("reentry_persists_difficulty",not different(label,"difficulty-second","reentered",(178,93,298,109)))
            av.click(304,34);av.click(160,48);snap(label,"first-restored")
            av.command("key","Return");time.sleep(1.5);snap(label,"key-ok")
            after=cfg(saves);results[label]["ok_config"]=after
            shutil.copyfile(saves/"battle.cfg",av.EVIDENCE/(label+"-ok-battle.cfg"))
            check("keyboard_ok_persists_first",after["mission"]==0 and after["difficulty"]==1 and after["darkness"]==15)
            check("keyboard_ok_changes_screen",different(label,"first-restored","key-ok",(8,8,312,190)))
            check("healthy",proc.poll() is None and "[ERROR]" not in log.read_text(errors="replace") and "[FATAL]" not in log.read_text(errors="replace"))
        finally:
            results[label]["checks"]=checks
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=4)
                except sp.TimeoutExpired:proc.kill();proc.wait()
            if log.exists():shutil.copyfile(log,av.EVIDENCE/(label+"-engine.log"))

for label,(package,pin) in packages.items():
    results[label]={"package":pin}
    try:
        run(label,package,pin);results[label]["status"]="PASS"
    except Exception as exc:
        results[label]["status"]="FAIL";results[label]["error"]=str(exc)
        print(label,"FAIL",exc)
for step in ("menu","setup","pressed","open","hover-second","selected-second","outside-dismiss","difficulty-open","difficulty-second","slider-held","slider-released","after-inapplicable","toggle-visible","toggle-on","toggle-off","key-cancel","reentered","first-restored","key-ok"):
    files=[av.EVIDENCE/(label+"-"+step+".png") for label in packages]
    if all(f.is_file() for f in files):
        pair=Image.new("RGB",(640,200))
        for i,f in enumerate(files):pair.paste(Image.open(f).convert("RGB").resize((320,200),Image.Resampling.NEAREST),(i*320,0))
        pair.save(av.EVIDENCE/(step+"-pair.png"))
results["scope"]="Native paired state/input witnesses; visual state legibility independently reviewed, physical human/controller acceptance separate."
results["stock_sha256"]=av.sha(av.STOCK)
results["parity"]=(results["old"].get("cancel_config") is not None and results["old"].get("cancel_config")==results["ramp"].get("cancel_config") and results["old"].get("ok_config")==results["ramp"].get("ok_config"))
(av.EVIDENCE/"index2-results.json").write_text(json.dumps(results,indent=2))
print(json.dumps(results,indent=2))
need(all(results[k]["status"]=="PASS" for k in packages) and results["parity"],"incomplete native qualification")
