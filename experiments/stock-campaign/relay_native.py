"""Native equal-horizon control: same admitted stock tactical save, no seed edits."""
import hashlib,json,os,shutil,subprocess as sp,time
from pathlib import Path
from zipfile import ZipFile
from PIL import Image,ImageOps
import yaml
ROOT=Path(os.environ['RUNNER_TEMP']); OUT=ROOT/'tac-c-evidence'; OUT.mkdir(exist_ok=True)
GAME='164e0f1a22df57b39e4e6163629887dbbdf2fdc109ada91d7e0d4abca6110187'
SEED='76aad79fb544845e0b61e0043c7fdbdd3cf48e69136fb1b53be1f2277335deda'
STOCK=ROOT/'oxce-build/bin/openxcom'
def check(ok,msg):
 if not ok: raise RuntimeError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def command(*args):sp.run(['xdotool',*map(str,args)],check=True)
def get(raw):
 h,s=list(yaml.safe_load_all(raw)); b=s['battleGame'];check(h['version']=='Extended 8.6.5' and h['mods']==['signal-frontier ver: 0.1.0'] and b['missionType']=='STR_SF_RELAY','wrong native envelope');return b

def focused(b):
 u=next(x for x in b['units'] if x['id']==1);w=next((x for x in b['items'] if x.get('owner')==1 and x.get('inventoryslot')=='STR_RIGHT_HAND'),None);a=next((x for x in b['items'] if w and x['id']==w.get('ammoItem')),None)
 return dict(turn=b['turn'],selected=b.get('selectedUnit'),position=u['position'],tu=u['tu'],energy=u['energy'],health=u['health'],kneeling=u.get('kneeled',u.get('kneeling',False)),reserve=b['tuReserved'],ammo=a.get('ammoqty') if a else None,direction=u['direction'],visible_hostiles=[x['id'] for x in b['units'] if x['faction']==1 and x.get('visible',False)],units=[dict(id=x['id'],faction=x['faction'],health=x['health'],stun=x.get('stunlevel',0),position=x['position'],status=x['status'],visible=bool(x.get('visible',False)),killed_by=x.get('killedBy'),stats=x.get('tempUnitStatistics'),fatal_wounds=x.get('fatalWounds'),armor=x.get('armor')) for x in b['units']])
class Session:
 def __init__(self,label,seed):
  self.label=label;self.profile=OUT/label;self.profile.mkdir();p=self.profile
  with ZipFile(ROOT/'build-duration/signal-frontier-source.zip') as z:z.extractall(p)
  for folder in ('common','standard'):shutil.copytree(ROOT/'oxce-src/bin'/folder,p/'data'/folder)
  (p/'config').mkdir();(p/'config/options.cfg').write_text('options:\n  fullscreen: false\n  musicVolume: 0\n  soundVolume: 0\n  playIntro: false\n  customInitialBase: false\nmods:\n  - id: signal-frontier\n    active: true\n')
  saves=p/'user/signal-frontier';saves.mkdir(exist_ok=True);self.slot=saves/'tac-observed.sav';self.slot.write_bytes(seed);self.seed=seed;self.quick=saves/'_quick_.asav';self.log=p/'user/openxcom.log';self.console=(OUT/(label+'-console.txt')).open('w');command('mousemove',3,3)
  self.proc=sp.Popen([str(STOCK),'-data',str(p/'data'),'-user',str(p/'user'),'-config',str(p/'config'),*(['-load',self.slot.name] if seed else [])],cwd=p,env=dict(os.environ,SDL_AUDIODRIVER='dummy'),stdout=self.console,stderr=sp.STDOUT)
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
 def snap(self,name,required=True):
  check(not self.quick.exists(),'stale F5');self.frame(name);command('key','F5')
  try:self.wait(lambda l:self.quick.exists() and self.quick.stat().st_size>0,'fresh F5 unavailable',4)
  except RuntimeError as err:
   if required or str(err)!='fresh F5 unavailable':raise
   self.frame(name+'-f5-blocked');return None
  time.sleep(.5);raw=self.quick.read_bytes();self.quick.unlink();check(self.slot.read_bytes()==self.seed,'source slot mutated');(OUT/(self.label+'-'+name+'.sav')).write_bytes(raw);b=get(raw);v=focused(b);print('NATIVE_STATE',self.label,name,sha(raw),json.dumps(v,sort_keys=True));return raw,v
 def close(self):
  if self.proc.poll() is None:
   self.proc.terminate()
   try:self.proc.wait(3)
   except sp.TimeoutExpired:self.proc.kill();self.proc.wait()
  self.console.close()
  if self.log.exists():shutil.copyfile(self.log,OUT/(self.label+'-openxcom.log'))
def key(k):command('key',k);time.sleep(.6)
def click(x,y):command('mousemove',2*x+1,2*y+1,'sleep','.12','mousedown','1','sleep','.1','mouseup','1');time.sleep(2.2);command('mousemove',620,275)
def same(v,b):check(v==b,'focused native state differs')
def settled(v):return not any(u['status'] in (1,2,3,4,5) for u in v['units'])
def ocr(p):
 im=Image.open(p).convert('L');im=ImageOps.autocontrast(im).resize((im.width*3,im.height*3));dest=p.with_suffix('.ocr.png');im.save(dest)
 words=sp.check_output(['tesseract',str(dest),'stdout','--psm','11'],stderr=sp.DEVNULL,text=True).upper();print('OCR',p.name,repr(words));return words
def cold(mode,raw,v):
 sess=Session(mode+'-cold',raw)
 try:sess.load();_,w=sess.snap('reopen');same(w,v);print('PASS_NATIVE_COLD',mode)
 finally:sess.close()
def strategic(session,tag):
 for i in range(7):
  session.frame(tag+str(i))
  check(not session.quick.exists(),'stale F5')
  key('F5');time.sleep(1)
  if session.quick.exists():
   raw=session.quick.read_bytes();session.quick.unlink()
   (OUT/(tag+'.sav')).write_bytes(raw)
   h,g=yaml.safe_load_all(raw)
   check('battleGame' not in g and h['version']=='Extended 8.6.5','not strategic')
   crew=g['bases'][0]['soldiers']
   check(sorted(u['id'] for u in crew)==[1,2,3,4],'lost or unexpected crew')
   return raw,g
  key('Return')
 raise RuntimeError('strategic save not reached')
def withdraw(mode,raw):
 s=Session(mode+'-egress',raw)
 try:
  s.load();s.frame('restored')
  click(256,168);s.frame('count');click(242,117)
  _,cancel=s.snap('cancel');same(cancel,focused(get(raw)))
  click(256,168);s.frame('confirm');click(75,117);s.frame('debrief')
  click(35,186);campaign,g=strategic(s,mode+'-post')
 finally:s.close()
 s=Session(mode+'-strategic',campaign)
 try:
  s.load();_,g2=strategic(s,mode+'-reload')
  for field in ('soldiers','items'):
   check(g['bases'][0].get(field)==g2['bases'][0].get(field),'cold base mismatch '+field)
  print('WITHDRAWAL_RELOAD_PASS',mode)
 finally:s.close()

def run():
 p=ROOT/'build-duration/signal-frontier-source.zip';check(sha(p.read_bytes())==GAME,'wrong game');a=list((ROOT/'p0seed').rglob('orient-observe-orient.sav'));check(len(a)==1,'missing or ambiguous genuine visible tactical seed');seed=a[0].read_bytes();check(sha(seed)==SEED,'wrong seed');base=focused(get(seed))
 check(base['turn']==1 and base['selected']==1 and base['position']==[13,13,0] and base['tu']==63 and base['energy']==53 and base['ammo']==8 and base['reserve']==0 and base['direction']==1 and base['visible_hostiles']==[1000001] and len(base['units'])==7,'wrong exact visible native fixture')
 if os.environ['CELL']=='polish':
  from relay_patch import change
  candidate=p.with_name('relay.zip');change(p,candidate,'both');p.rename(p.with_name('baseline.zip'));candidate.rename(p)
 menu=Session('brief',b'')
 try:
  menu.wait(lambda l:'OpenXcom started successfully!' in l,'startup');time.sleep(3)
  menu.frame('menu');click(209,94);menu.frame('setup');key('Return');time.sleep(1);menu.frame('orders')
 finally:menu.close()
 receipt={'seed':SEED,'game':sha(p.read_bytes()),'initial':base,'choices':{}}
 def save(): (OUT/'receipt.json').write_text(json.dumps(receipt,indent=2))
 errors=[]
 for mode,k in [('snap-end','2'),('aimed-end','1')]:
  sess=Session(mode,seed)
  try:
   sess.load();_,start=sess.snap('before');same(start,base)
   if k in ('1','2'):
    key('Home');sess.frame('centered');key('e');menu=sess.frame('weapon-menu');ocr(menu)
    key(k);sess.frame('target-mode');click(256,118)
    for i in range(4):
     result=sess.snap('after-shot-%d'%i,required=False)
     if result and settled(result[1]):break
     time.sleep(1)
    else: raise RuntimeError('no settled native shot')
    raw,v=result;receipt['choices'][mode]={'status':'OBSERVED_NOT_QUALIFIED','observed':v};save()
    check(v['turn']==base['turn'] and v['ammo']==base['ammo']-1 and v['tu']<base['tu'] and v['position']==base['position'],'shot gate not met')
    # Clear targeting with native right-click, not Escape; capture and cold reload settled state.
    command('mousemove',353,189,'click','3');time.sleep(.5);raw,v2=sess.snap('clear-target');same(v2,v);v=v2
   elif k=='F2':
    key('F2');raw,v=sess.snap('reserve');check(v['reserve']==8 and v['ammo']==base['ammo'] and v['tu']==base['tu'] and v['units']==base['units'],'reserve changed unrelated state')
   else:
    raw,v=sess.snap('default-reserve-off');same(v,base)
   receipt['choices'][mode]={'status':'SETTLED_PRE_TURN','pre_end_turn':v};save()
   check(v['turn']==1 and v['selected']==1 and settled(v) and v['health']>next(u['stun'] for u in v['units'] if u['id']==1) and v['health']>0,'unsafe to end turn with unsettled or incapacitated selected unit')
   key('BackSpace');time.sleep(2)
   for i in range(12):
    result=sess.snap('turn-probe-%d'%i,required=False)
    if result:
     raw,v2=result
     if v2['turn']==2 and v2['selected'] in (1,2,3,4) and settled(v2):break
     if v2['turn']==2 and v2['selected']==-1 and settled(v2):key('Tab')
     check(v2['turn']<=2,'unexpected turn advance beyond comparator')
    else:
     frame=sess.frame('turn-modal-%d'%i);words=ocr(frame)
     if 'SIGNAL FRONTIER' in words and 'CLICK OR PRESS A KEY' in words:
      click(160,139)
     elif 'HAS DIED' in words and 'FATAL WOUND' in words:
      click(160,121)
    time.sleep(1.0)
   else:raise RuntimeError('settled next player turn not observed')
   receipt['choices'][mode]['next_player_turn']=v2;save();v=v2
   sess.close()
   cold(mode,raw,v)
   withdraw(mode,raw)
   receipt['choices'][mode]['status']='PASS_NATIVE_EQUAL_HORIZON_COLD';save()
  except Exception as err:
   errors.append(mode+': '+str(err));receipt['choices'].setdefault(mode,{})['error']=str(err);save();print('CELL_FAILURE',mode,str(err))
  finally:
   if not sess.console.closed:sess.close()
 try:
  withdraw('no-shot',seed)
  sess=Session('step',seed)
  try:
   sess.load();key('Home');sess.frame('centered');click(160,103);raw,v=sess.snap('one')
   if v['position']==base['position']:
    click(160,103);raw,v=sess.snap('two')
   check(max(abs(i-j) for i,j in zip(v['position'],base['position']))==1 and v['tu']<base['tu'] and v['ammo']==8,'movement')
  finally:sess.close()
  cold('step',raw,v)
  receipt['move']=v;save()
 except Exception as err:
  errors.append('withdrawal control or move: '+str(err));save()
 if not errors:
  check(all(x['next_player_turn']['turn']==2 for x in receipt['choices'].values()),'mismatched horizon');receipt['status']='PASS_NATIVE_EQUAL_HORIZON_COMPARISON';save()
 else:
  receipt['status']='PARTIAL_NATIVE_OR_FAILED';receipt['errors']=errors;save();raise RuntimeError('; '.join(errors))
if __name__=='__main__':run()
