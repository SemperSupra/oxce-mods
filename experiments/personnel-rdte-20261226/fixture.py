"""Disposable public-only native hire/delivery fixture; no engine changes."""
import hashlib,json,os,shutil,subprocess as sp,time
from pathlib import Path
from zipfile import ZipFile
import yaml
ROOT=Path(os.environ['RUNNER_TEMP']); E=ROOT/'personnel-evidence'; E.mkdir(exist_ok=True)
P=ROOT/'personnel-profile'; P.mkdir()
stock=ROOT/'oxce-build/bin/openxcom'; content=ROOT/'build/signal-frontier-source.zip'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(test,msg):
    if not test: raise RuntimeError(msg)
def cmd(*args):sp.run(['xdotool',*map(str,args)],check=True)
def click(x,y):
    cmd('mousemove',x*2,y*2,'click',1);time.sleep(.45)
def frame(label):sp.run(['scrot','-o',str(E/(label+'.png'))],check=True)
with ZipFile(content) as z:z.extractall(P)
for folder in ('common','standard'):shutil.copytree(ROOT/'oxce-src/bin'/folder,P/'data'/folder)
# The only rule experiment is expedited delivery, not product content or pin.
r=P/'user/mods/signal-frontier/Ruleset/10-core.rul'; before=r.read_bytes(); old=b'timePersonnel: 72'; new=b'timePersonnel: 1'
check(before.count(old)==1,'timePersonnel baseline changed');r.write_bytes(before.replace(old,new,1))
print('FIXTURE_DELTA',json.dumps({'path':str(r.relative_to(P)),'before':hashlib.sha256(before).hexdigest(),'after':sha(r),'from':72,'to':1,'baseline_zip':sha(content)}))
(P/'config').mkdir();(P/'config/options.cfg').write_text('options:\n  fullscreen: false\n  playIntro: false\n  musicVolume: 0\n  soundVolume: 0\n  customInitialBase: false\nmods:\n  - id: signal-frontier\n    active: true\n')
saves=P/'user/signal-frontier';saves.mkdir(exist_ok=True);q=saves/'_quick_.asav';log=P/'user/openxcom.log'
console=(E/'console.txt').open('w');proc=sp.Popen([str(stock),'-data',str(P/'data'),'-user',str(P/'user'),'-config',str(P/'config')],cwd=P,env=dict(os.environ,SDL_AUDIODRIVER='dummy'),stdout=console,stderr=sp.STDOUT)
def health():
    check(proc.poll() is None,'native process exited')
    l=log.read_text(errors='replace') if log.exists() else ''
    check('[FATAL]' not in l and '[ERROR]' not in l,'native log error')
    return l
def wait(f,seconds=12):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        health()
        if f():return True
        time.sleep(.15)
    return False
def snap(label,required=True):
    check(not q.exists(),'stale quicksave');cmd('key','F5')
    if not wait(lambda:q.exists() and q.stat().st_size>0,3):
        frame(label+'-blocked')
        if required:raise RuntimeError('missing native F5: '+label)
        return None
    time.sleep(.6); out=E/(label+'.sav');out.write_bytes(q.read_bytes());q.unlink()
    docs=list(yaml.safe_load_all(out.read_bytes())); game=next(d for d in docs if isinstance(d,dict) and 'bases' in d);base=game['bases'][0]
    result={'funds':game['funds'][-1] if isinstance(game['funds'],list) else game['funds'],'time':game.get('time'),'scientists':base.get('scientists',0),'engineers':base.get('engineers',0),'soldiers':len(base.get('soldiers',[])),'transfers':base.get('transfers',[]),'facilities':base.get('facilities',[])}
    print('NATIVE_SAVE_STATE',label,sha(out),json.dumps(result,sort_keys=True));return result
try:
    check(wait(lambda:'OpenXcom started successfully!' in health(),24),'startup missing');time.sleep(1.25)
    cmd('key','Escape');time.sleep(1.4);frame('menu');click(108,99);frame('difficulty');click(116,171);frame('placement');click(162,102);cmd('key','End');cmd('key','--repeat',48,'--delay',5,'BackSpace');cmd('type','--delay',80,'Personnel RDT');cmd('key','Return');time.sleep(1);frame('named-base')
    base=snap('baseline');check((base['soldiers'],base['scientists'],base['engineers'])==(4,4,0),'unexpected baseline workforce');check(not base['transfers'],'unexpected baseline transfers')
    click(287,16);frame('basescape');click(251,168);frame('purchase-initial')
    # Source-confirmed order: surveyor, scientist, engineer; up-arrow x240.
    click(240,58);click(240,66);click(240,74);frame('purchase-selected');click(80,184);time.sleep(.5);frame('purchase-confirmed');click(251,194);time.sleep(.4);frame('geoscape-return')
    hired=snap('hired-queued'); t=hired['transfers'];counts=(sum(1 for a in t if 'soldier' in a),sum(a.get('scientists',0) for a in t),sum(a.get('engineers',0) for a in t));check(counts==(1,1,1),'incorrect native transfer quantities: '+str(counts));check(all(a['hours']==1 for a in t),'unexpected transfer countdown');check(base['funds']-hired['funds']==110100,'incorrect purchase cost')
    print('PASS_NATIVE_HIRE_QUEUE_FUNDS',counts,base['funds']-hired['funds'])
    for i in range(1,9):
        cmd('key','5','sleep','0.18','key','1');time.sleep(.2)
        arrived=snap('advance-'+str(i),False)
        if arrived is None:
            cmd('key','Escape','key','1');time.sleep(.4);arrived=snap('advance-dismissed-'+str(i),False)
        if arrived and (arrived['soldiers'],arrived['scientists'],arrived['engineers'])==(5,5,1) and not arrived['transfers']:
            print('PASS_NATIVE_DELIVERY_ROSTER',json.dumps(arrived,sort_keys=True));break
    else:raise RuntimeError('native arrival not evidenced in bounded pulses')
except Exception:
    frame('failure');raise
finally:
    if proc.poll() is None:
        proc.terminate()
        try:proc.wait(timeout=3)
        except sp.TimeoutExpired:proc.kill();proc.wait()
    if log.exists():shutil.copyfile(log,E/'openxcom.log')
    console.close()
