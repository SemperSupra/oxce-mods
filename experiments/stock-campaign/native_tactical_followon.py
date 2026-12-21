"""Stock OXCE player movement / turn-start repair. Requires exact source package."""
import base64, json, os, struct, subprocess as sp, time
from pathlib import Path
import yaml
from native_av_wall import ROOT, STOCK, CONTENT, EVIDENCE, profile, require, capture, command, click, sha

def tactical(slot):
    h,s=yaml.safe_load_all(slot.read_bytes())
    require(h["version"]=="Extended 8.6.5" and h["mods"]==["signal-frontier ver: 0.1.0"],"incorrect engine/master")
    b=s["battleGame"]
    require(b["missionType"]=="STR_SF_RELAY" and "SFROOM" in b["mapdatasets"],"incorrect tactical fixture")
    return b

def tile_map(b):
    def size(k): 
        v=b[k]
        return ord(v) if isinstance(v,str) and len(v)==1 and not v.isdecimal() else int(v)
    n=b["tileTotalBytesPer"]
    require(n==23 and size("tileIndexSize")==4 and size("tileIDSize")==2 and size("tileSetIDSize")==2,"unexpected tile format")
    raw=b["binTiles"]
    if isinstance(raw,str): raw=base64.b64decode(raw)
    require(len(raw)==b["totalTiles"]*n,"tile blob length mismatch")
    d={}
    for i in range(0,len(raw),n):
        idx,*v=struct.unpack_from("<I8hBBB",raw,i)
        x=idx%b["width"]; y=(idx//b["width"])%b["length"]; z=idx//(b["width"]*b["length"])
        d[(x,y,z)]=(v[:4],v[4:8],v[-1])
    return d

def selected(b):
    return next(u for u in b["units"] if u["id"]==b["selectedUnit"])
def pos(u): return tuple(u["position"])
def stats(b):
    u=selected(b)
    return {"turn":b["turn"],"id":u["id"],"position":pos(u),"tu":u["tu"],"faction":u["faction"]}
def adjacent(a):
    x,y,z=a
    return [(x+1,y,z),(x-1,y,z),(x,y+1,z),(x,y-1,z)]
def edge(t,a,c):
    x,y,z=a;X,Y,Z=c
    require(Z==z and abs(X-x)+abs(Y-y)==1,"not cardinal neighbors")
    k=(max(x,X),y,z) if x!=X else (x,max(y,Y),z)
    if k not in t:return (-1,-1)
    ids,sets,_=t[k];i=1 if x!=X else 2
    return ids[i],sets[i]
def empty(t,p,occupied):
    return p in t and t[p][0][0]>=0 and t[p][0][3]<0 and p not in occupied

def main():
    p,saves,argv=profile("tactical-followon",0)
    log=p/"user/openxcom.log"; quick=saves/"_quick_.asav"
    console=(EVIDENCE/"followon-console.txt").open("w")
    proc=sp.Popen(argv,cwd=p,env=dict(os.environ,SDL_AUDIODRIVER="dummy"),stdout=console,stderr=sp.STDOUT)
    results={"stock_package_sha256":sha(CONTENT),"stock_binary_sha256":sha(STOCK),
             "hostile_path":"NOT_RUN","door_state":"NOT_RUN"}
    def healthy():
        require(proc.poll() is None,"stock exited")
        s=log.read_text(errors="replace") if log.exists() else ""
        require(not any(x in s for x in ("[FATAL]","[ERROR]","cutscene definition empty")),"engine log error")
    def f5(label):
        require(not quick.exists(),"stale save")
        command("key","F5")
        stop=time.monotonic()+7
        while time.monotonic()<stop:
            healthy()
            if quick.exists() and quick.stat().st_size>0:break
            time.sleep(.1)
        require(quick.exists() and quick.stat().st_size>0,"missing fresh tactical F5")
        time.sleep(.8)
        out=EVIDENCE/(label+".sav")
        out.write_bytes(quick.read_bytes());quick.unlink()
        b=tactical(out)
        print("TACTICAL_STATE",label,sha(out),json.dumps(stats(b)),flush=True)
        return b
    def move(b,target,label):
        a=pos(selected(b));dx=target[0]-a[0];dy=target[1]-a[1]
        require(target[2]==a[2] and max(abs(dx),abs(dy))<=4,"target outside bounded view")
        command("key","Home");time.sleep(.4)
        # Stock Camera translates map axes by (+16,+8) and (-16,+8);
        # centered tile interior at logical (176,104) on the 320x200 view.
        x=176+16*(dx-dy);y=104+8*(dx+dy)
        require(20<=x<300 and 30<=y<138,"target under HUD or outside view")
        click(x,y);time.sleep(2.2);capture(label+"-one-click")
        q=f5(label+"-one")
        if pos(selected(q))==a and selected(q)["tu"]==selected(b)["tu"]:
            click(x,y);time.sleep(2.2);capture(label+"-two-click")
            q=f5(label+"-two")
        require(q["turn"]==b["turn"] and q["selectedUnit"]==b["selectedUnit"],"turn or selected unit changed")
        return q
    try:
        until=time.monotonic()+20
        while time.monotonic()<until:
            healthy()
            if log.exists() and "OpenXcom started successfully!" in log.read_text():break
            time.sleep(.1)
        time.sleep(1.25);command("key","Escape");time.sleep(1.6)
        click(210,100);capture("followon-setup")
        click(58,184);capture("followon-briefing")
        click(160,173);capture("followon-inventory")
        click(255,11);time.sleep(1.1);capture("followon-turn-prompt")
        # First probe sent F5 to this modal; stock NextTurnState consumes any key.
        command("key","space");time.sleep(1.1);capture("followon-battle")
        b=f5("followon-start");results["tactical_f5"]="PASS"
        t=tile_map(b);sf=b["mapdatasets"].index("SFROOM")
        a=pos(selected(b));occ={pos(u) for u in b["units"] if u["id"]!=b["selectedUnit"]}
        solid={(17,sf),(18,sf),(2,sf),(3,sf)}
        from collections import deque
        q=deque([(a,[a])]);seen={a};choice=None
        while q:
            cur,path=q.popleft()
            if len(path)>5:continue
            if len(path)>1:
                for c in adjacent(cur):
                    if empty(t,c,occ) and edge(t,cur,c) in solid:
                        choice=(path,c);break
            if choice:break
            for c in adjacent(cur):
                if c not in seen and empty(t,c,occ) and edge(t,cur,c)[0]<0:
                    seen.add(c);q.append((c,path+[c]))
        require(choice is not None,"no nearby reachable empty tile beside solid wall")
        path,target=choice;print("PLANNED_NATIVE_PLAYER_WALL_TEST",path,target)
        for i,c in enumerate(path[1:]):
            before=stats(b);b=move(b,c,"followon-step-"+str(i))
            require(pos(selected(b))==c and selected(b)["tu"]<before["tu"],"ordinary move not witnessed")
        results["ordinary_player_move"]="PASS"
        # Drain TUs along an already demonstrated unblocked edge, preserving
        # enough for one normal step but too little for a detour where feasible.
        wall_side=path[-1];walk_side=path[-2]
        observed_cost=before["tu"]-selected(b)["tu"]
        while selected(b)["tu"]>=observed_cost*4:
            b=move(b,walk_side,"followon-drain-"+str(selected(b)["tu"])+"a")
            require(pos(selected(b))==walk_side,"drain outbound failed")
            b=move(b,wall_side,"followon-drain-"+str(selected(b)["tu"])+"b")
            require(pos(selected(b))==wall_side,"drain return failed")
        before=stats(b)
        require(before["tu"]>=observed_cost,"insufficient TU even for positive direct control")
        q=move(b,target,"followon-wall")
        after=stats(q)
        results["wall_attempt"]={"before":before,"after":after,"target":target,"edge":edge(t,wall_side,target),"open_step_tu":observed_cost}
        # Only zero-position and TU change after a matching input warrants
        # refusal; movement around a route is explicitly not classified here.
        if after["position"]==before["position"] and after["tu"]==before["tu"]:
            results["player_solid_wall"]="REFUSED_WITH_TU_FOR_NORMAL_STEP"
        else:
            results["player_solid_wall"]="INCONCLUSIVE_PATH_OR_INPUT"
        print("TACTICAL_FOLLOWON",json.dumps(results))
        require(results["player_solid_wall"]=="REFUSED_WITH_TU_FOR_NORMAL_STEP","solid-wall refusal was not directly witnessed")
    except Exception as e:
        results["failure"]=str(e);capture("followon-failure");raise
    finally:
        (EVIDENCE/"tactical-result.json").write_text(json.dumps(results,indent=2))
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=4)
            except sp.TimeoutExpired:proc.kill();proc.wait()
        console.close()
        if log.exists():(EVIDENCE/"followon-engine.log").write_bytes(log.read_bytes())

if __name__=="__main__":main()
