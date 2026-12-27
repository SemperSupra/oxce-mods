"""Native choice comparison: same admitted stock tactical save, no seed edits."""
import hashlib,json,os,shutil,subprocess as sp,time
from pathlib import Path
from zipfile import ZipFile
from PIL import Image
import yaml
ROOT=Path(os.environ['RUNNER_TEMP']); OUT=ROOT/'tac-a-evidence'; OUT.mkdir(exist_ok=True)
GAME='164e0f1a22df57b39e4e6163629887dbbdf2fdc109ada91d7e0d4abca6110187'
SEED='b2a8622eb247fc3c21e63a65fe84246a4e81cd7e8e1acd04ac5ce8cafd7204b8'
STOCK=ROOT/'oxce-build/bin/openxcom'
def check(ok,msg):
 if not ok: raise RuntimeError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def command(*args):sp.run(['xdotool',*map(str,args)],check=True)
def get(raw):
 h,s=list(yaml.safe_load_all(raw)); b=s['battleGame'];check(h['version']=='Extended 8.6.5' and h['mods']==['signal-frontier ver: 0.1.0'] and b['missionType']=='STR_SF_RELAY','wrong native envelope');return b

def focused(b):
 check(b['selectedUnit']==1 and b['turn']==1,'wrong unit or turn');u=next(x for x in b['units'] if x['id']==1);w=next(x for x in b['items'] if x.get('owner')==1 and x.get('inventoryslot')=='STR_RIGHT_HAND');a=next(x for x in b['items'] if x['id']==w['ammoItem']);return dict(position=u['position'],tu=u['tu'],energy=u['energy'],health=u['health'],kneeling=u.get('kneeled',u.get('kneeling',False)),reserve=b['tuReserved'],ammo=a['ammoqty'],direction=u['direction'],motion=u['motionPoints'],visible_hostiles=[x['id'] for x in b['units'] if x['faction']==1 and x.get('visible',False)],units=[(x['id'],x['faction'],x['health']) for x in b['units']])
class Session:
 def __init__(self,label,seed):
  self.label=label;self.profile=OUT/label;self.profile.mkdir();p=self.profile
  with ZipFile(ROOT/'build-duration/signal-frontier-source.zip') as z:z.extractall(p)
  for folder in ('common','standard'):shutil.copytree(ROOT/'oxce-src/bin'/folder,p/'data'/folder)
  (p/'config').mkdir();(p/'config/options.cfg').write_text('options:\n  fullscreen: false\n  musicVolume: 0\n  soundVolume: 0\n  playIntro: false\n  customInitialBase: false\nmods:\n  - id: signal-frontier\n    active: true\n')
  saves=p/'user/signal-frontier';saves.mkdir(exist_ok=True);self.slot=saves/'tac-observed.sav';self.slot.write_bytes(seed);self.seed=seed;self.quick=saves/'_quick_.asav';self.log=p/'user/openxcom.log';self.console=(OUT/(label+'-console.txt')).open('w');command('mousemove',3,3)
  self.proc=sp.Popen([str(STOCK),'-data',str(p/'data'),'-user',str(p/'user'),'-config',str(p/'config'),'-load',self.slot.name],cwd=p,env=dict(os.environ,SDL_AUDIODRIVER='dummy'),stdout=self.console,stderr=sp.STDOUT)
 def wait(self,f,msg,limit=15):
  end=time.monotonic()+limit
  while time.monotonic()<end:
   check(self.proc.poll() is None,'early native process exit'); log=self.log.read_text(errors='replace') if self.log.exists() else '';check(not any(x in log for x in ('[ERROR]','[FATAL]')),'native engine log error')
   if f(log):return
   time.sleep(.15)
  raise RuntimeError(msg)
 def load(self):
  self.wait(lambda l:'OpenXcom started successfully!' in l,'missing startup'); self.wait(lambda l:'Loading saved game passed as parameter' in l,'missing load');time.sleep(1.2)
 def frame(self,name):
  p=OUT/(self.label+'-'+name+'.png');sp.run(['scrot','-o',str(p)],check=True);check(Image.open(p).size==(640,400),'unexpected viewport');return p
 def snap(self,name):
  check(not self.quick.exists(),'stale F5');self.frame(name);command('key','F5');self.wait(lambda l:self.quick.exists() and self.quick.stat().st_size>0,'fresh F5 unavailable',6);time.sleep(.4);raw=self.quick.read_bytes();self.quick.unlink();check(self.slot.read_bytes()==self.seed,'source slot mutated');(OUT/(self.label+'-'+name+'.sav')).write_bytes(raw);b=get(raw);v=focused(b);print('NATIVE_STATE',self.label,name,sha(raw),json.dumps(v,sort_keys=True));return raw,v
 def close(self):
  if self.proc.poll() is None:
   self.proc.terminate()
   try:self.proc.wait(3)
   except sp.TimeoutExpired:self.proc.kill();self.proc.wait()
  self.console.close()
  if self.log.exists():shutil.copyfile(self.log,OUT/(self.label+'-openxcom.log'))
def same_baseline(v,b):
 check(v==b,'baseline native state differs')
def same_no_damage(v,b):
 check(v['units']==b['units'] and v['ammo']==b['ammo'] and v['health']==b['health'],'unexpected injury or ammunition expenditure')
def key(k):command('key',k);time.sleep(.6)
def click(x,y):command('mousemove',2*x+1,2*y+1,'sleep','.12','mousedown','1','sleep','.1','mouseup','1');time.sleep(1.4);command('mousemove',620,275)
def run():
 p=ROOT/'build-duration/signal-frontier-source.zip';check(sha(p.read_bytes())==GAME,'wrong game');a=list((ROOT/'p0seed').rglob('cold-tactical.sav'));check(len(a)==1,'missing or ambiguous genuine tactical seed');seed=a[0].read_bytes();check(sha(seed)==SEED,'wrong seed');b=get(seed);base=focused(b);check(base['position']==[13,13,0] and base['tu']==65 and base['energy']==53 and base['ammo']==8 and base['reserve']==0 and len(base['units'])==7 and not base['kneeling'],'wrong exact native fixture')
 results={};states={}
 for mode in ('hold-kneel','orient-observe'):
  sess=Session(mode,seed)
  try:
   sess.load(); _,start=sess.snap('before');same_baseline(start,base)
   if mode=='hold-kneel':
    key('k');raw,v=sess.snap('kneel');check(v['position']==base['position'] and v['kneeling'] and 0<v['tu']<base['tu'],'kneel did not cost TU or preserve position');same_no_damage(v,base)
    key('F2');raw,v2=sess.snap('reserve-snap');check(v2['reserve']!=base['reserve'] and v2['kneeling'] and v2['tu']==v['tu'],'reserve change or cost not as expected');v=v2
   else:
    key('Home');sess.frame('centered');click(192,102);raw,v=sess.snap('orient');check(v['position']==base['position'] and v['direction']==1 and v['direction']!=base['direction'] and v['tu']==base['tu']-2 and v['energy']==base['energy'] and not v['kneeling'] and v['visible_hostiles']==[1000001] and not base['visible_hostiles'],'expected native orientation and hostile detection not observed');same_no_damage(v,base)
   results[mode]=v;states[mode]=raw
  finally:sess.close()
 for mode in results:
  sess=Session(mode+'-cold',states[mode]);
  try:sess.load();_,v=sess.snap('reopen');same_baseline(v,results[mode]);print('PASS_NATIVE_CHOICE_COLD',mode)
  finally:sess.close()
 check(results['hold-kneel']['visible_hostiles']==[] and results['orient-observe']['visible_hostiles']==[1000001] and results['hold-kneel']['reserve']==8 and results['orient-observe']['reserve']==0,'distinct readiness/information not observed')
 receipt={'status':'NATIVE_MATCHED_ORIENTATION_READINESS_PASS','seed':SEED,'game':GAME,'initial':base,'choices':results,'movement':{'status':'NOT_RUN'}}
 print('PASS_MATCHED_TACTICAL_CHOICES',json.dumps(receipt,sort_keys=True));(OUT/'receipt.json').write_text(json.dumps(receipt,indent=2))
 sess=Session('move-probe',seed)
 try:
  sess.load();_,start=sess.snap('before');same_baseline(start,base)
  key('Home');sess.frame('centered');click(160,103);raw,v=sess.snap('clear-left-one');same_no_damage(v,base)
  if v['position']==base['position']:
   # A second click at same observed clear tile is bounded and captured.
   click(160,103);raw,v=sess.snap('clear-left-two');same_no_damage(v,base)
  receipt['movement']={'status':'FAILED_MOVEMENT_GATE','observed':v};(OUT/'receipt.json').write_text(json.dumps(receipt,indent=2))
  d=[abs(a-b) for a,b in zip(v['position'],base['position'])]
  check(v['position']!=base['position'] and max(d)==1 and d[2]==0 and v['tu']<base['tu'] and v['energy']<=base['energy'] and not v['kneeling'],'clear adjacent movement not observed')
 finally:sess.close()
 sess=Session('move-probe-cold',raw)
 try:sess.load();_,cold=sess.snap('reopen');same_baseline(cold,v)
 finally:sess.close()
 receipt['movement']={'status':'PASS_NATIVE_ADJACENT_MOVEMENT_COLD','observed':v};(OUT/'receipt.json').write_text(json.dumps(receipt,indent=2));print('PASS_ADJACENT_MOVEMENT_COLD',json.dumps(v,sort_keys=True))
if __name__=='__main__':run()
