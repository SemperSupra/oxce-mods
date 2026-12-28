"""Native survey victory attempt from genuine tactical save; ordinary UI inputs and read-only state oracle."""
import json, os, shutil, subprocess as sp, time
from pathlib import Path
from zipfile import ZipFile
from PIL import Image, ImageOps
import yaml
from reload import ROOT, STOCK, sha, check, capture, command, click
from verify_campaign import inspect, progress

EXPECTED_GAME="763b485b80197031f6e5b956119daaa18ca44f62d3d766888a4da40c889d60d6"
EXPECTED_SEED="094377636b01ce43cb7188a82c31f31ddf40d5e93a61821f9256ccec4ed22677"
EXPECTED_LANDING="5455fd5a9c22320fcdd04a5449d4c4cea1214b804b47ae9a67ad5b0cc841ced3"
def unique(root,name):
    a=list(root.rglob(name)); check(len(a)==1,"missing/ambiguous "+name); return a[0]
def read(raw):
    h,s=yaml.safe_load_all(raw)
    check(h["version"]=="Extended 8.6.5" and h["mods"]==["signal-frontier ver: 0.1.0"],"wrong stock or original master")
    return h,s
def tactical(s):
    b,=s["bases"]; c,=b["crafts"]; m,=[x for x in s["missionSites"] if x.get("id")==1]
    bg=s.get("battleGame") or {}
    check(bg.get("missionType")=="STR_SF_RELAY","wrong generated tactical mission")
    units=bg.get("units") or []
    factions={i:sum(u.get("originalFaction",u.get("faction"))==i for u in units) for i in (0,1)}
    check(factions[0]==4 and factions[1]>=3 and bg.get("turn")==1,"wrong player/contact/turn fixture")
    check(c["type"]=="STR_SF_RESPONDER" and c["id"]==1 and c.get("inBattlescape") is True,"wrong tactical responder")
    check(m["deployment"]=="STR_SF_RELAY" and m["type"]=="STR_SF_OPENING_RELAY_MISSION" and m.get("inBattlescape") is True,"wrong tactical opening site")
    return sorted(x["id"] for x in b["soldiers"])
def main():
    content=ROOT/"build-duration/signal-frontier-source.zip"; check(sha(content.read_bytes())==EXPECTED_GAME,"candidate hash changed")
    source,=(ROOT/"travel").glob("tactical-opening*.sav")
    seed=source.read_bytes();print("FRESH_BATTLE",sha(seed))
    
    h,s=read(seed); crew=tactical(s); before_count=len(s.get("missionStatistics") or [])
    print("QUALIFIED_INPUT",EXPECTED_GAME,sha(seed),crew)
    p=ROOT/"campaign-opening"; p.mkdir()
    def prepare(profile,data):
        (profile/"config").mkdir(parents=True)
        with ZipFile(content) as z: z.extractall(profile)
        for folder in ("common","standard"):
            shutil.copytree(ROOT/"oxce-src/bin"/folder,profile/"data"/folder)
        (profile/"config/options.cfg").write_text("options:\n  fullscreen: false\n  musicVolume: 0\n  soundVolume: 0\n  customInitialBase: false\nmods:\n  - id: signal-frontier\n    active: true\n")
        saves=profile/"user/signal-frontier"; saves.mkdir(exist_ok=True)
        slot=saves/"p0-observed.sav"; slot.write_bytes(data)
        return slot,saves/"_quick_.asav",profile/"user/openxcom.log"
    class Session:
        def __init__(self,profile,data,label):
            self.profile=profile; self.label=label; self.slot,self.quick,self.log=prepare(profile,data)
            self.console=(p/(label+"-console.txt")).open("w")
            command("mousemove",3,3)
            args=[str(STOCK),"-data",str(profile/"data"),"-user",str(profile/"user"),"-config",str(profile/"config"),"-load",self.slot.name]
            self.proc=sp.Popen(args,cwd=profile,env=dict(os.environ,SDL_AUDIODRIVER="dummy"),stdout=self.console,stderr=sp.STDOUT)
        def observe(self):
            return self.log.read_text(errors="replace") if self.log.exists() else ""
        def healthy(self):
            check(self.proc.poll() is None,"early native process exit")
            check(not any(bad in self.observe() for bad in ("[FATAL]","[ERROR]")),"stock log error")
        def wait(self,ready,reason,limit=12):
            end=time.monotonic()+limit
            while time.monotonic()<end:
                self.healthy()
                if ready(): return
                time.sleep(.1)
            raise RuntimeError(reason)
        def load(self):
            self.wait(lambda:"OpenXcom started successfully!" in self.observe(),"no startup",18)
            self.wait(lambda:"Loading saved game passed as parameter" in self.observe(),"no cold load request",15)
        def frame(self,label):
            x=p/(label+".png"); capture(x); self.healthy(); return x
        def f5(self,label,required=True,limit=4):
            check(not self.quick.exists(),"stale quicksave")
            command("key","F5")
            try: self.wait(lambda:self.quick.is_file() and self.quick.stat().st_size>0,"missing fresh F5 "+label,limit)
            except RuntimeError as err:
                if required or str(err)!="missing fresh F5 "+label: raise
                self.frame(label+"-blocked"); return None
            time.sleep(.5); self.healthy()
            raw=self.quick.read_bytes(); (p/(label+".sav")).write_bytes(raw); self.quick.unlink()
            check(raw.startswith(b"name: _quick_.asav"),"unexpected fresh F5 header")
            print("FRESH_NATIVE_SAVE",label,sha(raw),len(raw)); return raw
        def close(self):
            print("NATIVE_LOG",self.label,sha(self.observe().encode()),self.proc.poll())
            if self.proc.poll() is None:
                self.proc.terminate()
                try: self.proc.wait(timeout=3)
                except sp.TimeoutExpired: self.proc.kill();self.proc.wait()
            self.console.close()
            if self.log.exists(): shutil.copyfile(self.log,p/(self.label+"-openxcom.log"))
    def ocr(path,box=None):
        src=Image.open(path).convert("L")
        if box: src=src.crop(box)
        src=ImageOps.autocontrast(src).resize((src.width*4,src.height*4),Image.Resampling.NEAREST)
        dest=path.with_suffix(".ocr.png"); src.save(dest)
        words=sp.check_output(["tesseract",str(dest),"stdout","--psm","6" if box else "11"],stderr=sp.DEVNULL,text=True).upper()
        print("OCR",path.name,repr(words)); return words
    sess=Session(p/"first",seed,"first")
    def active(u):
        return u["health"]>0 and u.get("stunlevel",0)<u["health"] and u.get("status") not in (6,7) and all(z>=0 for z in u["position"])
    def summary(bg):
        return {"turn":bg["turn"],"selected":bg.get("selectedUnit"),"units":[{k:u.get(k) for k in ("id","faction","position","tu","health","stunlevel","status","visible")} for u in bg["units"]]}
    def sample_count(state):
        return sum(b.get("items",{}).get("STR_SF_RELAY_SAMPLE",0) for b in state.get("bases",[]))
    counter=0
    before_samples=sample_count(s)
    def snap(label,required=True,limit=2):
        nonlocal counter
        counter+=1
        raw=sess.f5("%03d-"%counter+label,required=required,limit=limit)
        if raw is None:return None
        _,state=read(raw); bg=state.get("battleGame")
        if bg: print("TACTICAL_STATE",label,json.dumps(summary(bg),sort_keys=True))
        return state
    def select(uid,state):
        for j in range(5):
            bg=state["battleGame"]
            if bg.get("selectedUnit")==uid:return state
            command("key","Tab");time.sleep(.2)
            nxt=snap("select-%d"%uid)
            check(nxt and nxt.get("battleGame"),"no tactical state after unit selection")
            state=nxt
        raise RuntimeError("could not select live player "+str(uid))
    def move_or_fire(uid,state,target,fire=False):
        bg=state["battleGame"]; u=next(x for x in bg["units"] if x["id"]==uid)
        dx=target[0]-u["position"][0]; dy=target[1]-u["position"][1]
        # Exact stock Camera::centerOnPosition and map selector formulas for 32x40 tiles.
        x=176+16*(dx-dy); y=94+8*(dx+dy)
        if not (18<=x<=301 and 15<=y<=135):return state,False
        command("key","Home");time.sleep(.25)
        if fire:
            command("key","e");time.sleep(.25);command("key","2");time.sleep(.25)
        click(x,y);command("mousemove",590,375)
        time.sleep(2.2 if fire else 1.1)
        nxt=snap(("fire" if fire else "move")+"-%d"%uid,required=False)
        if nxt is None:
            time.sleep(2);nxt=snap("settle-%d"%uid,required=False)
        if nxt is None:return None,True
        if not nxt.get("battleGame"):return nxt,True
        for settle in range(3):
            if not any(a.get("status") in (1,2,3,4,5) for a in nxt["battleGame"]["units"]):break
            time.sleep(1.5); nxt=snap("stable-%d-%d"%(uid,settle),required=False)
            if nxt is None or not nxt.get("battleGame"):return nxt,True
        check(not any(a.get("status") in (1,2,3,4,5) for a in nxt["battleGame"]["units"]),"native tactical action still unsettled")
        v=next(x for x in nxt["battleGame"]["units"] if x["id"]==uid)
        moved=v["position"]!=u["position"]; spent=v["tu"]<u["tu"]
        changed=spent or moved
        print("LEGAL_UI_ACTION",uid,"FIRE" if fire else "MOVE",target,(x,y),"changed",changed,"moved",moved,"spent",spent,"position",v["position"],"tu",v["tu"])
        if fire:
            # Always clear targeting before movement/next selection. Native right-map click is safe; never Escape.
            if not changed: sess.frame("blocked-fire-%03d"%counter)
            command("mousemove",353,189,"click","3");time.sleep(.3)
            after=snap("cancel-target-%d"%uid,required=False)
            if after is not None:nxt=after
        return nxt,changed
    def debrief():
        frame=sess.frame("mission-debrief")
        words=ocr(frame,(0,0,640,70))
        print("DEBRIEF_SCREEN_OBSERVED",sha(frame.read_bytes()),repr(words))
        # Confirm actual result screen only, not a hidden movement or pending action.
        check(("SITE" in words and "SECUR" in words) or ("SURVEY" in words and "COMPLET" in words),"no recognized original relay debrief")
        click(36,185);time.sleep(1.2);sess.frame("post-debrief")
        raw=sess.f5("post-result",required=False)
        if raw is None:
            command("key","Return");time.sleep(.8);sess.frame("post-debrief-retry")
            raw=sess.f5("post-result-retry")
        return raw
    def end_turn(state):
        oldturn=state["battleGame"]["turn"]
        command("key","BackSpace");time.sleep(3)
        for attempt in range(10):
            time.sleep(1.3)
            nxt=snap("end-turn-%d-%d"%(oldturn,attempt),required=False)
            if nxt is None:
                frame=sess.frame("end-turn-screen-%d-%d"%(oldturn,attempt))
                words=ocr(frame,(80,115,560,300))
                if 'SIGNAL FRONTIER' in words and 'A KEY' in words:
                    click(160,139);time.sleep(.7)
                if 'SECUR' in ocr(frame,(0,0,640,70)):return None
                if 'UNCONSCIOUS' in words or 'PANICKED' in words or 'BERSERK' in words:
                    click(160,121);time.sleep(.8)
                if "HAS DIED" in words and "FATAL WOUND" in words:
                    print("ACK_NATIVE_FATAL_WOUND",repr(words),sha(frame.read_bytes()))
                    click(160,121);time.sleep(.8)
                continue
            bg=nxt.get("battleGame")
            if not bg:return nxt
            selected=next((x for x in bg["units"] if x["id"]==bg.get("selectedUnit")),None)
            if bg["turn"]>oldturn and not any(u.get("status") in (1,2,3,4,5) for u in bg["units"]) and bg.get("selectedUnit")==-1:
                command("key","Tab");time.sleep(.3);nxt=snap("select-after-turn-%d"%oldturn,required=False)
                if nxt is None:continue
                bg=nxt.get("battleGame")
                if not bg:return nxt
                selected=next((x for x in bg["units"] if x["id"]==bg.get("selectedUnit")),None)
            if bg["turn"]>oldturn and selected and selected["faction"]==0 and not any(u.get("status") in (1,2,3,4,5) for u in bg["units"]):
                print("PASS_NATIVE_PLAYER_TURN_ADVANCE",oldturn,bg["turn"]);return nxt
            print("NATIVE_INTERIM_HOSTILE_OR_UNSETTLED",oldturn,bg["turn"],bg.get("selectedUnit"))
        return None
    try:
        sess.load();time.sleep(1.0);sess.frame("cold-tactical")
        state=snap("cold-tactical",required=False)
        if state is None:
            command("key","Return");time.sleep(.8);state=snap("cold-tactical-retry")
        check(tactical(state)==crew,"cold tactical crew changed")
        # Grounded initial deck moves, subsequent patrol waypoints are fixed map sectors; only visible contacts targeted.
        # Save data is read-only feedback, no tactical quickload/restart inside this rep.
        patrol={1:[(14,13),(14,11),(15,10),(15,8),(15,5),(12,5)],2:[(16,12),(17,11),(17,9),(16,7),(14,7),(12,5)],3:[(16,15),(18,14),(18,12),(17,10),(16,7)],4:[(12,15),(11,14),(9,14),(7,14),(5,14),(5,10),(5,7)]}
        # Mirror the sweep around the actual craft quadrant. Remap crew by
        # their start pads so movement through each edge stays local.
        pads={u['id']:u['position'][:2] for u in state['battleGame']['units'] if u['faction']==0}
        flipx=sum(a for a,b in pads.values())<40
        flipy=sum(b for a,b in pads.values())<40
        def mirror(x,y):return (19-x if flipx else x,19-y if flipy else y)
        slots={(13,13):1,(16,13):2,(16,16):3,(13,16):4}
        patrol={uid:[mirror(*xy) for xy in patrol[slots[mirror(*pad)]]] for uid,pad in pads.items()}
        print('PAD_SWEEP',pads,patrol)
        def alive_enemies(bg,visible=False):
            return [u for u in bg["units"] if u["faction"]==1 and active(u) and (u.get("visible",False) or not visible)]
        outcome=None
        for rep in range(10):
            if not state or not state.get("battleGame"):break
            bg=state["battleGame"];sess.frame("turn-%02d-start"%bg["turn"])
            if not alive_enemies(bg):break
            live=[u["id"] for u in bg["units"] if u["faction"]==0 and active(u)]
            if not live:break
            for uid in live:
                if not state or not state.get("battleGame"):break
                bg=state["battleGame"];unit=next(u for u in bg["units"] if u["id"]==uid)
                if not active(unit):continue
                state=select(uid,state)
                for k in range(4):
                    if not state or not state.get("battleGame"):break
                    bg=state["battleGame"];unit=next(u for u in bg["units"] if u["id"]==uid)
                    if not active(unit) or unit["tu"]<10:break
                    targets=sorted(alive_enemies(bg,True),key=lambda q:sum(abs(q["position"][i]-unit["position"][i]) for i in (0,1)))
                    fired=False
                    if unit["tu"]>=max(16,round(unit["currStats"]["tu"]*.32)):
                        for target in targets:
                            state,fired=move_or_fire(uid,state,target["position"],True)
                            if state is None or fired:break
                    if not state or not state.get("battleGame"):break
                    if fired:continue
                    bg=state["battleGame"];unit=next(u for u in bg["units"] if u["id"]==uid)
                    goal=patrol[uid][min(rep,len(patrol[uid])-1)]
                    if list(goal)==unit["position"][:2]:break
                    origin=unit['position'][:2]
                    goal=tuple(q+max(-2,min(2,t-q)) for q,t in zip(origin,goal))
                    state,moved=move_or_fire(uid,state,[*goal,0])
                    if not moved:break
                    if unit["tu"]<20:break
                if state is None:break
            if state is None or not state.get("battleGame"):break
            bg=state["battleGame"];oldturn=bg["turn"]
            if not alive_enemies(bg):break
            state=end_turn(state)
        if state and state.get('battleGame'):
            check(not alive_enemies(state['battleGame']),'bounded combat exhausted')
            command("key","BackSpace");time.sleep(3)
        for n in range(10):
            frame=sess.frame("resolve-native-result-%02d"%n)
            title=ocr(frame,(0,0,640,70))
            if ("SITE" in title and "SECUR" in title) or ("SURVEY" in title and "COMPLET" in title):break
            middle=ocr(frame,(80,115,560,300))
            if "SIGNAL FRONTIER" in middle and "CLICK OR PRESS A KEY" in middle and ("PROBES" in middle or "SURVEY" in middle or "TURN" in middle):
                print("ACK_NATIVE_NEXT_TURN",repr(middle),sha(frame.read_bytes()));click(160,139);time.sleep(1.0)
            elif "UNCONSCIOUS" in middle or "PANICKED" in middle:
                click(160,121)
            elif "HAS DIED" in middle and "FATAL WOUND" in middle:
                print("ACK_NATIVE_FATAL_WOUND",repr(middle),sha(frame.read_bytes()));click(160,121)
            time.sleep(1.0)
        else: raise RuntimeError("native end turn did not reach recognized debrief")
        post=debrief()
        _,state=read(post)
        check(not state.get("battleGame"),"not strategic post-result state")
        stats=state.get("missionStatistics") or []
        check(len(stats)==before_count+1,"missing exactly one new native mission statistic")
        result=stats[-1];check(result.get("type")=="STR_SF_RELAY","wrong post-result mission type")
        actual_samples=sample_count(state)
        print("NATIVE_RESULT",json.dumps(result,sort_keys=True),"samples before/after",before_samples,actual_samples)
        check(result.get("success") is True and actual_samples>before_samples,"not successful relay sample result")
        check(not any(m.get("id")==1 for m in state.get("missionSites",[])),"opening site still present")
        print("PASS_NATIVE_RELAY_VICTORY_SAMPLE",actual_samples-before_samples)
        check(sess.slot.read_bytes()==seed,"source cold slot modified")
    except Exception:
        print("NATIVE_FAILURE",sess.observe()[-5000:]);capture(p/"failure.png");raise
    finally:sess.close()
    sess=Session(p/"reopen",post,"reopen")
    try:
        sess.load();time.sleep(1.0);sess.frame("post-victory-cold-open")
        reread=sess.f5("post-victory-cold")
        _,state=read(reread)
        check(not state.get("battleGame") and (state.get("missionStatistics") or [])==stats,"post-victory reload lost native mission stats")
        check(sample_count(state)==actual_samples,"post-victory reload lost samples")
        check(sess.slot.read_bytes()==post,"post-victory input changed")
        print("PASS_NATIVE_POST_VICTORY_COLD_RELOAD",sha(reread),actual_samples)
    except Exception:
        print("NATIVE_FAILURE",sess.observe()[-5000:]);capture(p/"reopen-failure.png");raise
    finally:sess.close()
if __name__=="__main__":main()
