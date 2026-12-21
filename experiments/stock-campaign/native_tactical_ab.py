"""Public stock tactical differential: actual same save, same input, two exact assets.
No engine patch, no game source modifications. Candidate and prior package preserved.
"""
import json, os, subprocess as sp, time, wave
from collections import deque
from pathlib import Path
import native_av_wall as av
from native_tactical_followon import tactical, tile_map, selected, pos, stats, adjacent, edge, empty

ROOT, STOCK, EVIDENCE=av.ROOT,av.STOCK,av.EVIDENCE
CANDIDATE=av.CONTENT
BASELINE=ROOT/"baseline-build/signal-frontier-source.zip"
EXPECTED_CANDIDATE="46ddcbebf7bb5e21f1921bf3b378d6b2a09a5aeb334ddad1b61817e07d6fd0a0"

def require(test,reason): av.require(test,reason)
def project(a,target):
    # Pinned Camera.cpp: 32×40 BLANKS, 320×200 less 56px HUD.
    # Map::setSelectorPosition adds spriteHeight/4 before Camera conversion.
    dx,dy=target[0]-a[0],target[1]-a[1]
    require(target[2]==a[2],"different tactical level")
    return 176+16*(dx-dy),94+8*(dx+dy)

def inverse(a,x,y):
    # Model actual stock C++ arithmetic (division truncates toward zero).
    require(a[2]==0,"oracle bounded to ground level")
    ox=160-16*(a[0]-a[1]); oy=72-8*(a[0]+a[1])
    sy=y+40//4-32//2
    rawy=-x+ox+2*sy-2*oy
    rawx=sy-oy-int(rawy/4)-32//4
    return (int(rawx/8),int(rawy/32),a[2])

def projection_controls():
    # Prior actual failure is the negative control: 160,96 yielded (3,14,0).
    require(inverse((3,13,0),160,96)==(3,14,0),"failed replay of old projection")
    n=0
    for x in range(1,19):
        for y in range(1,19):
            a=(x,y,0)
            for dx in (-1,0,1):
                for dy in (-1,0,1):
                    target=(x+dx,y+dy,0)
                    require(inverse(a,*project(a,target))==target,"projection failed synthetic cell")
                    n+=1
    print("PROJECTION_CONTROLS",n,"old observed failure reproduced, corrected inverse green",flush=True)

class Session:
    def __init__(self,label,package,volume=0,saved=None):
        self.label=label
        av.CONTENT=package
        self.p,self.saves,argv=av.profile(label,volume,saved)
        self.log=self.p/"user/openxcom.log"
        self.quick=self.saves/"_quick_.asav"
        self.console=(EVIDENCE/(label+"-console.txt")).open("w")
        self.proc=sp.Popen(argv,cwd=self.p,env=dict(os.environ,SDL_AUDIODRIVER="pulse"),stdout=self.console,stderr=sp.STDOUT)
        self.last=None
    def observe(self):
        return self.log.read_text(errors="replace") if self.log.exists() else ""
    def healthy(self):
        require(self.proc.poll() is None,"stock exited")
        require(not any(x in self.observe() for x in ("[FATAL]","[ERROR]","cutscene definition empty")),"engine log error")
    def wait(self,fn,reason,t=20):
        end=time.monotonic()+t
        while time.monotonic()<end:
            self.healthy()
            if fn():return
            time.sleep(.1)
        raise RuntimeError(reason)
    def start(self,saved=False):
        self.wait(lambda:"OpenXcom started successfully!" in self.observe(),"stock startup absent")
        time.sleep(1.25)
        if saved:
            loading="Loading saved game passed as parameter"
            if loading not in self.observe():av.command("key","Escape")
            self.wait(lambda:loading in self.observe(),"stock load absent")
            time.sleep(1.8);av.capture(self.label+"-loaded")
        else:
            av.command("key","Escape");time.sleep(1.6)
            av.click(210,100);av.capture(self.label+"-setup")
            av.click(58,184);av.capture(self.label+"-briefing")
            av.click(160,173);av.capture(self.label+"-inventory")
            av.click(255,11);time.sleep(1.1);av.capture(self.label+"-turn-prompt")
            av.command("key","space");time.sleep(1.1);av.capture(self.label+"-battle")
    def f5(self,label):
        require(not self.quick.exists(),"stale quicksave")
        av.command("key","F5")
        try:self.wait(lambda:self.quick.exists() and self.quick.stat().st_size>0,"tactical F5 absent",7)
        except RuntimeError as err:
            # F5 may first dismiss the stock NextTurnState. Retain the screenshot
            # then try once; no replacement/fabrication of the save.
            if str(err)!="tactical F5 absent":raise
            av.capture(label+"-f5-first-absent")
            av.command("key","F5")
            self.wait(lambda:self.quick.exists() and self.quick.stat().st_size>0,"tactical F5 still absent",7)
        time.sleep(.8)
        out=EVIDENCE/(label+".sav")
        out.write_bytes(self.quick.read_bytes());self.quick.unlink()
        self.last=out;b=tactical(out)
        print("TACTICAL_STATE",label,av.sha(out),json.dumps(stats(b)),flush=True)
        return b
    def move(self,b,target,label,second_click=True):
        a=pos(selected(b));dx=target[0]-a[0];dy=target[1]-a[1]
        require(max(abs(dx),abs(dy))<=4,"target outside bounded view")
        av.command("key","Home");time.sleep(.4)
        x,y=project(a,target)
        require(inverse(a,x,y)==tuple(target),"screen inverse mismatch")
        require(20<=x<300 and 30<=y<138,"target under HUD or outside view")
        print("TACTICAL_INPUT",label,a,target,(x,y),flush=True)
        av.click(x,y);time.sleep(1.7);av.capture(label+"-one-click");q=self.f5(label+"-one")
        if second_click and stats(q)==stats(b):
            av.click(x,y);time.sleep(1.7);av.capture(label+"-two-click");q=self.f5(label+"-two")
        require(q["turn"]==b["turn"] and q["selectedUnit"]==b["selectedUnit"],"turn or selected unit changed")
        return q
    def record_pcm(self,label,seconds=10):
        raw=EVIDENCE/(label+".pcm")
        with raw.open("wb") as file:
            rec=sp.Popen(["parec","--device=oxce_avqa.monitor","--raw","--format=s16le","--rate=22050","--channels=1"],stdout=file)
            try:
                end=time.monotonic()+seconds
                while time.monotonic()<end:self.healthy();time.sleep(.2)
            finally:rec.terminate();rec.wait(timeout=5)
        samples=raw.read_bytes();require(len(samples)%2==0 and len(samples)>=22050*2*5,"PCM capture too short/odd")
        with wave.open(str(EVIDENCE/(label+".wav")),"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(22050);w.writeframes(samples)
        print("TACTICAL_PCM",label,av.sha(raw),len(samples),flush=True)
    def stop(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:self.proc.wait(timeout=4)
            except sp.TimeoutExpired:self.proc.kill();self.proc.wait()
        self.console.close()
        if self.log.exists():(EVIDENCE/(self.label+"-engine.log")).write_bytes(self.log.read_bytes())

def plan_wall(b):
    t=tile_map(b);sf=b["mapdatasets"].index("SFROOM")
    a=pos(selected(b));occ={pos(u) for u in b["units"] if u["id"]!=b["selectedUnit"]}
    solid={(17,sf),(18,sf),(2,sf),(3,sf)}
    q=deque([(a,[a])]);seen={a}
    while q:
        cur,path=q.popleft()
        if len(path)>5:continue
        if len(path)>1:
            for c in adjacent(cur):
                if empty(t,c,occ) and edge(t,cur,c) in solid:
                    return path,c
        for c in adjacent(cur):
            if c not in seen and empty(t,c,occ) and edge(t,cur,c)[0]<0:
                seen.add(c);q.append((c,path+[c]))
    raise RuntimeError("no nearby reachable empty tile beside solid wall")

def ordinary(s,b,target,label):
    before=stats(b);q=s.move(b,target,label);after=stats(q)
    require(after["position"]==tuple(target) and after["tu"]<before["tu"],"ordinary positive move failed")
    return q,before["tu"]-after["tu"]

def same_fixture(b,a,target):
    u=stats(b);v=stats(a)
    require(u==v,"cold-loaded selected state differs")
    t,tt=tile_map(b),tile_map(a)
    require({k:v[:2] for k,v in t.items()}=={k:v[:2] for k,v in tt.items()},"cold-loaded structural tile map differs")
    require({k:v[2]&0x18 for k,v in t.items()}=={k:v[2]&0x18 for k,v in tt.items()},"cold-loaded door state differs")
    require(edge(t,u["position"],target)==edge(tt,v["position"],target),"wall edge differs")

def test_arm(label,package,seed,anchor,target,normal_cost,mute=False):
    s=Session(label,package,0,seed)
    try:
        s.start(saved=True);b=s.f5(label+"-before")
        same_fixture(b,anchor,target)
        if mute:s.record_pcm("tactical-muted",7)
        before=stats(b);q=s.move(b,target,label+"-wall");after=stats(q)
        receipt={"before":before,"after":after,"target":target,"edge":edge(tile_map(b),before["position"],target),"open_step_tu":normal_cost}
        print("ARM_RECEIPT",label,json.dumps(receipt),flush=True)
        return receipt
    finally:s.stop()

def plan_door(b):
    t=tile_map(b);sf=b["mapdatasets"].index("SFROOM")
    a=pos(selected(b));occ={pos(u) for u in b["units"] if u["id"]!=b["selectedUnit"]}
    doors={(4,sf),(19,sf)}
    q=deque([(a,[a])]);seen={a}
    while q:
        cur,path=q.popleft()
        if len(path)>10:continue
        for c in adjacent(cur):
            if empty(t,c,occ) and edge(t,cur,c) in doors:return path,c
            if c not in seen and empty(t,c,occ) and edge(t,cur,c)[0]<0:
                seen.add(c);q.append((c,path+[c]))
    raise RuntimeError("no reachable door with an empty opposite tile")

def door_trial(seed):
    s=Session("door-control",CANDIDATE,0,seed)
    try:
        s.start(saved=True);b=s.f5("door-start")
        path,target=plan_door(b);print("DOOR_PLAN",path,target,flush=True)
        for i,c in enumerate(path[1:]):b,_=ordinary(s,b,c,"door-approach-"+str(i))
        before=stats(b);t=tile_map(b);e=edge(t,before["position"],target)
        q=s.move(b,target,"door-cross");after=stats(q)
        new_edge=edge(tile_map(q),before["position"],target)
        receipt={"before":before,"after":after,"target":target,"door_edge_before":e,"door_edge_after":new_edge,
                 "traversed":after["position"]==tuple(target) and after["tu"]<before["tu"],
                 "tile_change":e!=new_edge}
        print("DOOR_RECEIPT",json.dumps(receipt),flush=True)
        return receipt
    finally:s.stop()

def hostile_trial(seed):
    s=Session("hostile-turn",CANDIDATE,0,seed)
    def hostiles(b):
        return {str(u["id"]):{"position":pos(u),"tu":u["tu"],"status":u.get("status")} for u in b["units"] if u["faction"]==1}
    try:
        s.start(saved=True);b=s.f5("hostile-before")
        before=hostiles(b);require(before,"no hostile units in native fixture")
        av.click(255,152);time.sleep(12);av.capture("hostile-after-end")
        # Turn-start modal, if present, must be dismissed before F5.
        av.command("key","space");time.sleep(1.0);q=s.f5("hostile-after")
        after=hostiles(q);require(q["turn"]>b["turn"],"hostile turn not completed")
        changed=[k for k in before.keys()&after.keys() if before[k]["position"]!=after[k]["position"]]
        receipt={"before_turn":b["turn"],"after_turn":q["turn"],"before":before,"after":after,"moved_ids":changed,
                 "qualification":"TURN_OBSERVED_ENDPOINTS_ONLY"}
        print("HOSTILE_ENDPOINTS",json.dumps(receipt),flush=True)
        return receipt
    finally:s.stop()

def main():
    result={"stock_binary":av.sha(STOCK),"candidate":av.sha(CANDIDATE),"baseline":av.sha(BASELINE),"hostile_path":"NOT_RUN","door_state":"NOT_RUN"}
    require(result["candidate"]==EXPECTED_CANDIDATE,"candidate package pin mismatch")
    projection_controls()
    s=Session("prepare",CANDIDATE,80)
    startfile=seed=None;anchor=None;target=None;cost=None
    try:
        s.start();b=s.f5("prepare-start");startfile=s.last
        result["fresh_tactical_save"]="PASS";s.record_pcm("tactical-active",10)
        path,target=plan_wall(b);print("WALL_PLAN",path,target,flush=True)
        for i,c in enumerate(path[1:]):b,cost=ordinary(s,b,c,"prepare-step-"+str(i))
        result["ordinary_move"]="PASS"
        wall_side,walk_side=path[-1],path[-2]
        while selected(b)["tu"]>=cost*3:
            b,_=ordinary(s,b,walk_side,"drain-"+str(selected(b)["tu"])+"a")
            b,_=ordinary(s,b,wall_side,"drain-"+str(selected(b)["tu"])+"b")
        require(cost<=selected(b)["tu"]<cost*3,"TU not bounded for direct control")
        anchor=b;seed=s.last
        result["wall_ready_save"]={"sha256":av.sha(seed),"state":stats(anchor),"target":target,"open_step_tu":cost}
    except Exception as e:
        result["prepare_failure"]=str(e);av.capture("prepare-failure")
    finally:s.stop()
    # Finish each independent arm and retain partial failures.
    if seed is not None:
        for label,package,mute in [("candidate",CANDIDATE,True),("baseline",BASELINE,False)]:
            try:result[label+"_arm"]=test_arm(label,package,seed,anchor,target,cost,mute)
            except Exception as e:result[label+"_arm_failure"]=str(e);av.capture(label+"-arm-failure")
        if "candidate_arm" in result and "baseline_arm" in result:
            c,r=result["candidate_arm"],result["baseline_arm"]
            refused=c["after"]==c["before"]
            crossed=r["after"]["position"]==tuple(target) and 0<r["before"]["tu"]-r["after"]["tu"]<=cost
            result["player_solid_wall"]="PASS_NATIVE_AB" if refused and crossed else "INCONCLUSIVE_OR_DEFECT"
    if startfile is not None:
        try:
            d=door_trial(startfile);result["door_trial"]=d
            result["door_state"]="TRAVERSED_AND_TILE_CHANGED" if d["traversed"] and d["tile_change"] else "INCONCLUSIVE_OR_DEFECT"
        except Exception as e:result["door_failure"]=str(e);av.capture("door-failure")
        try:result["hostile_turn"]=hostile_trial(startfile);result["hostile_path"]="ENDPOINTS_ONLY_NOT_PATH_QUALIFIED"
        except Exception as e:result["hostile_failure"]=str(e);av.capture("hostile-failure")
    (EVIDENCE/"tactical-ab-result.json").write_text(json.dumps(result,indent=2))
    print("TACTICAL_AB_RESULT",json.dumps(result),flush=True)
    require(result.get("player_solid_wall")=="PASS_NATIVE_AB","differential wall refusal not qualified")

if __name__=="__main__":main()
