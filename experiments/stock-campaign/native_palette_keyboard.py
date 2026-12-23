"""Stock keyboard shortcut and native battle.cfg persistence, independent of palette screenshots."""
import subprocess as sp,time,os,json
from pathlib import Path
import yaml
import native_av_wall as av
from native_tactical_followon import tactical
R,E=av.ROOT,av.EVIDENCE
result={"status":"NOT_QUALIFIED","arms":{}}
OLD=R/"baseline-build/signal-frontier-source.zip"; NEW=R/"build/signal-frontier-source.zip"
av.require(av.sha(OLD)=="c4bd4d9f42c1989690598b49201354baec9d44f27817ec26c03176da5128af70","old pin")
av.require(av.sha(NEW)=="b8b0ea87a95673f29875a1794aec85893a757d506f56d587d8fe818ef2f0897a","palette-only pin")
def moveaway():
 av.command("mousemove",11,11);time.sleep(.25)
def snap(label):
 moveaway();av.capture(label);return av.sha(E/(label+".png"))
def start(p,argv,label):
 con=(E/(label+"-console.txt")).open("w")
 proc=sp.Popen(argv,cwd=p,env=dict(os.environ,SDL_AUDIODRIVER="dummy"),stdout=con,stderr=sp.STDOUT)
 log=p/"user/openxcom.log"
 until=time.monotonic()+25
 while time.monotonic()<until:
  av.require(proc.poll() is None,"stock exited")
  if log.exists() and "OpenXcom started successfully!" in log.read_text(errors="replace"):break
  time.sleep(.2)
 else: raise RuntimeError("native startup absent")
 time.sleep(1.25);av.command("key","Escape");time.sleep(1.5)
 return proc,con,log
def stop(proc,con,log,label):
 if proc.poll() is None:
  proc.terminate()
  try:proc.wait(timeout=4)
  except sp.TimeoutExpired:proc.kill();proc.wait()
 con.close()
 if log.exists():(E/(label+"-engine.log")).write_bytes(log.read_bytes())
def cfg(path,label):
 av.require(path.exists(),"native battle.cfg absent")
 b=path.read_bytes();(E/(label+"-battle.cfg")).write_bytes(b);d=yaml.safe_load(b)
 return {k:d[k] for k in ("mission","craft","darkness","terrain","globeTexture","alienRace","difficulty","alienTech")}
try:
 for label,package in (("old",OLD),("new",NEW)):
  av.CONTENT=package;p,saves,argv=av.profile("persist-"+label,0)
  c=saves/"battle.cfg";arm={};result["arms"][label]=arm
  proc,con,log=start(p,argv,label+"-initial")
  try:
   menu=snap(label+"-menu");av.click(210,100);snap(label+"-setup")
   av.click(304,34);av.click(188,58);av.click(111,101);av.click(288,101);av.click(239,120)
   arm["selected"]=snap(label+"-selected")
   # Terrain control is not visible for this mission; click the empty area.
   av.click(75,130);arm["hidden_negative"]=snap(label+"-hidden-negative")
   av.require(arm["hidden_negative"]==arm["selected"],"hidden control click changed screen")
   av.command("key","Escape");time.sleep(.65);arm["return"]=snap(label+"-keyboard-cancel")
   av.require(arm["return"]==menu,"Escape did not return to native menu")
   arm["settings"]=cfg(c,label+"-saved")
   av.require(arm["settings"]["mission"]==1 and arm["settings"]["difficulty"]==1 and arm["settings"]["darkness"]>0,"native controls not retained")
  finally:stop(proc,con,log,label+"-initial")
  proc,con,log=start(p,argv,label+"-cold")
  try:
   av.click(210,100);arm["cold_selected"]=snap(label+"-cold-selected")
   av.require(arm["cold_selected"]==arm["selected"],"cold reopen screenshot differs")
   av.command("key","Return");time.sleep(2);arm["briefing"]=snap(label+"-keyboard-ok")
   av.require(arm["briefing"]!=arm["cold_selected"],"Return did not leave mission generator")
   arm["cold_settings"]=cfg(c,label+"-cold")
   av.require(arm["cold_settings"]==arm["settings"],"cold native config differed")
   av.require("[ERROR]" not in log.read_text(errors="replace") and "[FATAL]" not in log.read_text(errors="replace"),"native runtime error")
  finally:stop(proc,con,log,label+"-cold")
 av.require(result["arms"]["old"]["settings"]==result["arms"]["new"]["settings"],"paired real control configuration differs")
 result["status"]="PASS_NATIVE_ESCAPE_COLD_SETTINGS_RETURN_BRIEFING_NEEDS_VISUAL_REVIEW"
except Exception as exc:
 result["failure"]=str(exc);raise
finally:
 (E/"native-keyboard-settings-result.json").write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2),flush=True)
