"""Parser/guard unit tests only; synthetic dicts never used as native inputs."""
import copy, os, tempfile, unittest, yaml
from pathlib import Path
from PIL import Image
import progression as p

class Guards(unittest.TestCase):
 def states(self):
  # Unit-test model only. No .sav output or native engine launch.
  h={'version':'Extended 8.6.5','mods':['signal-frontier ver: 0.1.0'],'time':dict(year=2580,month=1,day=1,hour=12,minute=0,second=0)}
  g={'bases':[{'name':'TEST','crafts':[{'id':1,'status':'STR_OUT','fuel':1000}],'scientists':4,'soldiers':[{}]*4,'items':{p.SHELL:4}}], 'battleGame':{'missionType':p.OPENING},'missionStatistics':[]}
  post=copy.deepcopy(g);post.pop('battleGame');post['bases'][0]['items'][p.SAMPLE]=3;post['missionStatistics']=[dict(id=0,type=p.OPENING,success=True,score=36,markerId=1)]
  return h,g,post
 def parse(self,h,g):return p.read_state(yaml.safe_dump_all([h,g]).encode())
 def pair(self):h,g,post=self.states();return self.parse(h,g),self.parse(h,post)
 def test_valid_seed(self):p.validate_seed(*self.pair())
 def test_wrong_version_mods(self):
  for field,value in [('version','wrong'),('mods',['xcom1'])]:
   h,g,_=self.states();h[field]=value
   with self.assertRaises(RuntimeError):self.parse(h,g)
 def test_withdrawal_refused(self):
  h,g,post=self.states();post['missionStatistics'][0]['success']=False
  with self.assertRaises(RuntimeError):p.validate_seed(self.parse(h,g),self.parse(h,post))
 def test_sample_delta_refused(self):
  h,g,post=self.states();post['bases'][0]['items'][p.SAMPLE]=0
  with self.assertRaises(RuntimeError):p.validate_seed(self.parse(h,g),self.parse(h,post))
 def test_wrong_mission_refused(self):
  h,g,post=self.states();post['missionStatistics'][0]['type']='STR_SF_FIELD_CONTACT'
  with self.assertRaises(RuntimeError):p.validate_seed(self.parse(h,g),self.parse(h,post))
 def test_old_victory_refused(self):
  h,g,post=self.states();g['missionStatistics']=post['missionStatistics']
  with self.assertRaises(RuntimeError):p.validate_seed(self.parse(h,g),self.parse(h,post))
 def test_preexisting_discovery_refused(self):
  h,g,post=self.states();post['discovered']=[p.PASSIVE]
  with self.assertRaises(RuntimeError):p.validate_seed(self.parse(h,g),self.parse(h,post))
 def test_project_positive(self):
  _,seed=self.pair();now=copy.deepcopy(seed);now['projects']={p.EVIDENCE:{'assigned':4,'spent':0,'cost':18}}
  p.assert_project(now,p.EVIDENCE,seed)
 def test_wrong_project_refused(self):
  _,seed=self.pair();now=copy.deepcopy(seed);now['projects']={p.PASSIVE:{'assigned':4,'spent':0,'cost':24}}
  with self.assertRaises(RuntimeError):p.assert_project(now,p.EVIDENCE,seed)
 def test_route_reports_refused(self):
  _,seed=self.pair();now=copy.deepcopy(seed);now['discovered']=[next(iter(p.REPORTS))]
  with self.assertRaises(RuntimeError):p.assert_route(now,seed)
 def final_state(self):
  _,seed=self.pair();now=copy.deepcopy(seed);now['discovered']=list(p.ORDER);now['generatedEvents']={p.BRIEF:1};now['sites']=[dict(id=i, type=mission, deployment=deployment, detected=True,secondsRemaining=259200) for i,(deployment,mission) in enumerate(p.FOLLOWUPS.items(),1)]
  return seed,now
 def test_followups_positive(self):
  seed,now=self.final_state();p.assert_final(now,seed)
 def test_followups_hidden_expired_or_wrong(self):
  for field,bad in [('detected',False),('secondsRemaining',0),('type','STR_SF_FIELD_CONTACT_MISSION')]:
   seed,now=self.final_state();now['sites'][0][field]=bad
   with self.assertRaises(RuntimeError):p.assert_final(now,seed)
 def test_brief_once(self):
  seed,now=self.final_state();now['generatedEvents'][p.BRIEF]=2
  with self.assertRaises(RuntimeError):p.assert_final(now,seed)
 def test_mission_history_preserved(self):
  seed,now=self.final_state();now['missionStats']=[]
  with self.assertRaises(RuntimeError):p.assert_final(now,seed)
 @unittest.skipUnless(os.environ.get('FIELD_SAVE_REFERENCE') and os.environ.get('FIELD_RECEIPT_REFERENCE'),'actual qualified shell cold seed and receipt not supplied')
 def test_actual_field_seed_lineage(self):
  import json
  prior=p.read_state(Path(os.environ['FIELD_SAVE_REFERENCE']).read_bytes())
  staffed=p.read_state((Path(os.environ['RESEARCH_ORACLE_DIR'])/'staffed-STR_SF_SURVEY_SHELL-0.sav').read_bytes())
  initial=p.read_state((Path(os.environ['RESEARCH_ORACLE_DIR'])/'cold-input-0.sav').read_bytes())
  raw=Path(os.environ['FIELD_RECEIPT_REFERENCE']).read_bytes()
  self.assertEqual(p.sha(raw),os.environ['FIELD_RECEIPT_SHA'])
  rec=json.loads(raw)
  p.validate_field_seed(initial,staffed,prior,rec,staffed['sha'],os.environ['FIELD_SAVE_SHA'])
  for key,val in [('sample',0),('discovered',[p.SHELL,p.PASSIVE]),('scientists',0),('projects',{p.RELAY:{'assigned':4}}),('sha','0'*64)]:
   bad=copy.deepcopy(prior);bad[key]=val
   with self.assertRaises(RuntimeError):p.validate_field_seed(initial,staffed,bad,rec,staffed['sha'],os.environ['FIELD_SAVE_SHA'])
  bad=dict(rec,cold_reload_save_sha256='0'*64)
  with self.assertRaises(RuntimeError):p.validate_field_seed(initial,staffed,prior,bad,staffed['sha'],os.environ['FIELD_SAVE_SHA'])
 @unittest.skipUnless(os.environ.get('FIELD_PARTIAL_DIR'),'actual partial field native save directory not supplied')
 def test_actual_field_partial_completion_without_waiving_gap(self):
  root=Path(os.environ['FIELD_PARTIAL_DIR'])
  read=lambda n:p.read_state((root/n).read_bytes())
  prior=p.read_state(Path(os.environ['FIELD_SAVE_REFERENCE']).read_bytes())
  ci=read('field-cold-input.sav');staff=read('staffed-STR_SF_FIELD_EVIDENCE.sav');done=read('field-evidence-advance-1.sav')
  self.assertEqual(p.validate_field_partial(prior,ci,staff,done),345255)
  for key,val in [('sample',0),('discovered',[p.SHELL]),('scientists',0),('sites',staff['sites']),('time',staff['time'])]:
   bad=copy.deepcopy(done);bad[key]=val
   with self.assertRaises(RuntimeError):p.validate_field_partial(prior,ci,staff,bad)
  small=p.read_font(Path(os.environ['STOCK_FONT_DIR']));big=p.read_font(Path(os.environ['STOCK_FONT_DIR']),big=True)
  self.assertTrue(p.research_completed_modal(root/'0013-field-after-slow.png',small,big,p.EVIDENCE))
  self.assertFalse(p.research_completed_modal(root/'0013-field-after-slow.png',small,big,p.SHELL))
  self.assertTrue(p.field_available_modal(root/'0014-field-pulse-screen.png',small,big))
  self.assertFalse(p.relay_available_modal(root/'0014-field-pulse-screen.png',small,big))
  self.assertFalse(p.research_completed_modal(root/'0013-field-after-slow.png',small,big,p.RELAY))
  self.assertFalse(p.research_available_modal(root/'0014-field-pulse-screen.png',small,big))
 @unittest.skipUnless(os.environ.get('RELAY_SAVE_REFERENCE') and os.environ.get('RELAY_RECEIPT_REFERENCE'),'actual field cold persistence native seed and receipt not supplied')
 def test_actual_relay_seed_lineage(self):
  import json
  prior=p.read_state(Path(os.environ['RELAY_SAVE_REFERENCE']).read_bytes())
  complete=p.read_state((Path(os.environ['FIELD_PARTIAL_DIR'])/'field-evidence-advance-1.sav').read_bytes())
  raw=Path(os.environ['RELAY_RECEIPT_REFERENCE']).read_bytes()
  self.assertEqual(p.sha(raw),os.environ['RELAY_RECEIPT_SHA'])
  rec=json.loads(raw)
  p.validate_relay_seed(complete,prior,rec,os.environ['RELAY_SAVE_SHA'])
  for key,val in [('sample',0),('discovered',[p.SHELL]),('scientists',0),('projects',{p.RELAY:{'assigned':4}}),('sha','0'*64)]:
   bad=copy.deepcopy(prior);bad[key]=val
   with self.assertRaises(RuntimeError):p.validate_relay_seed(complete,bad,rec,os.environ['RELAY_SAVE_SHA'])
  bad=dict(rec,timed_gate='PASS')
  with self.assertRaises(RuntimeError):p.validate_relay_seed(complete,prior,bad,os.environ['RELAY_SAVE_SHA'])
 @unittest.skipUnless(os.environ.get('RELAY_PARTIAL_DIR'),'actual 34 paced relay F5 directory not supplied')
 def test_actual_relay_partial_paced_lineage(self):
  root=Path(os.environ['RELAY_PARTIAL_DIR'])
  prior=p.read_state(Path(os.environ['RELAY_SAVE_REFERENCE']).read_bytes())
  state,raw,max_gap=p.validate_relay_partial(prior,root,os.environ['RELAY_PARTIAL_SHA'])
  self.assertEqual(p.sha(raw),os.environ['RELAY_PARTIAL_SHA'])
  self.assertEqual((state['projects'][p.RELAY]['spent'],max_gap),(16,14480))
  with self.assertRaises(RuntimeError):p.validate_relay_partial(prior,root,'0'*64)
  frame=root/'0080-relay-pulse-screen.png'
  self.assertEqual(p.sha(frame.read_bytes()),'ed96225011b082f83f4416340eaf49dcca84515d72c1cb8af04ea59fb8ef6f35')
  small=p.read_font(Path(os.environ['STOCK_FONT_DIR']));big=p.read_font(Path(os.environ['STOCK_FONT_DIR']),big=True)
  self.assertFalse(p.signal_anomaly_modal(frame,small,big))
  self.assertFalse(p.research_completed_modal(frame,small,big,p.RELAY))
  self.assertFalse(p.relay_available_modal(frame,small,big))
  self.assertFalse(p.checkpoint_map_oracle(frame,Path(os.environ['MAP_SCREEN_REFERENCE'])))
 @unittest.skipUnless(os.environ.get('RESEARCH_ORACLE_DIR'),'actual prior native screenshot directory not supplied')
 def test_actual_research_pixel_oracle(self):
  root=Path(os.environ['RESEARCH_ORACLE_DIR'])
  actual=root/'0002-research-button-pixels.png'
  self.assertEqual(p.research_pixel_oracle(actual),p.RESEARCH_RGB_SHA)
  self.assertTrue(p.base_label_oracle(actual))
  with self.assertRaises(RuntimeError):p.base_label_oracle(root/'0001-guard.png')
  with self.assertRaises(RuntimeError):p.research_pixel_oracle(root/'0001-guard.png')
  im=Image.open(actual).convert('RGB')
  with tempfile.TemporaryDirectory() as work:
   neg=Path(work)/'negative.png'
   for rect in [(468,224,556,242),(468,276,556,294),(468,302,556,320),(468,328,556,346)]:
    x=im.copy();x.paste(x.crop(rect),p.RESEARCH_RECT[:2]);x.save(neg)
    with self.assertRaises(RuntimeError):p.research_pixel_oracle(neg)
   x=im.copy();x.paste(x.crop((384,274,640,294)),(384,378));x.save(neg)
   with self.assertRaises(RuntimeError):p.base_label_oracle(neg)
   with self.assertRaises(RuntimeError):p.research_pixel_oracle(neg)
   x=im.copy();old=x.getpixel((468,250));x.putpixel((468,250),(0,0,0) if old!=(0,0,0) else (255,255,255));x.save(neg)
   with self.assertRaises(RuntimeError):p.research_pixel_oracle(neg)
 @unittest.skipUnless(os.environ.get('RESEARCH_ORACLE_DIR') and os.environ.get('STOCK_FONT_DIR'),'actual stock font controls not supplied')
 def test_actual_stock_font_controls(self):
  from stock_font_label import read_font,match
  root=Path(os.environ['RESEARCH_ORACLE_DIR']);folder=Path(os.environ['STOCK_FONT_DIR'])
  small=read_font(folder);big=read_font(folder,big=True)
  current=Image.open(root/'0003-current-research.png').convert('RGB');base=Image.open(root/'0002-research-button-pixels.png');geo=Image.open(root/'0001-guard.png')
  controls=[('CURRENT RESEARCH',(10,16,630,50),big),('New Project',(16,352,312,384),small),('OK',(328,352,624,384),small)]
  for label,rect,font in controls:
   self.assertTrue(match(current,rect,font,label))
   self.assertFalse(match(current,rect,font,label+'x'))
   for wrong in (base,geo):
    try: result=match(wrong,rect,font,label)
    except ValueError: result=False
    self.assertFalse(result)
  self.assertFalse(match(current,controls[1][1],small,'OK'))
  self.assertFalse(match(current,controls[2][1],small,'New Project'))
  self.assertFalse(match(current,controls[1][1],small,'NEW PROJECT'))
  bad=current.copy();bad.putpixel((112,362),(0,0,0))
  try: result=match(bad,controls[1][1],small,'New Project')
  except ValueError: result=False
  self.assertFalse(result)
  with self.assertRaises(ValueError):match(current,controls[1][1],small,'New  Project')
  self.assertTrue(match(base,(384,248,640,268),small,'Research'))
  self.assertTrue(match(base,(384,378,640,398),small,'Geoscape'))
  offers=Image.open(root/'0004-research-offers.png')
  allocated=Image.open(root/'0005-research-allocation.png')
  staffed=Image.open(root/'0006-research-staffed.png')
  returned=Image.open(root/'0007-research-list-return.png')
  row=(106,108,486,124); ok=(328,292,534,324); number=(122,160,542,194)
  self.assertTrue(match(offers,row,small,'Reference survey shell'))
  self.assertFalse(match(offers,row,small,'Examine relay sample'))
  self.assertFalse(match(offers,(106,124,486,140),small,'Reference survey shell'))
  self.assertTrue(match(offers,ok,small,'OK'))
  self.assertTrue(match(returned,ok,small,'OK'))  # native return after pointer park
  self.assertTrue(match(allocated,number,big,'Scientists Allocated>0'))
  self.assertFalse(match(allocated,number,big,'Scientists Allocated>4'))
  self.assertTrue(match(staffed,number,big,'Scientists Allocated>4'))
  self.assertFalse(match(staffed,number,big,'Scientists Allocated>0'))
  actual=root/'0010-modal.png'
  self.assertTrue(p.contact2_modal(actual,small))
  for wrong in ('0001-guard.png','0003-current-research.png','0004-research-offers.png','0007-research-list-return.png'):
   self.assertFalse(p.contact2_modal(root/wrong,small))
  with tempfile.TemporaryDirectory() as work:
   out=Path(work)/'negative.png';im=Image.open(actual).convert('RGB')
   bad=im.copy();bad.putpixel((58,110),(0,0,0));bad.save(out)
   self.assertFalse(p.contact2_modal(out,small))
   bad=im.copy();bad.paste(bad.crop((56,236,456,260)),(56,300));bad.save(out)
   self.assertFalse(p.contact2_modal(out,small))
  anomaly=root/'0011-modal.png'
  self.assertTrue(p.signal_anomaly_modal(anomaly,small,big))
  for wrong in ('0001-guard.png','0003-current-research.png','0004-research-offers.png','0010-modal.png'):
   self.assertFalse(p.signal_anomaly_modal(root/wrong,small,big))
  with tempfile.TemporaryDirectory() as work:
   out=Path(work)/'negative-anomaly.png';im=Image.open(anomaly).convert('RGB')
   bad=im.copy();bad.paste(bad.crop((56,340,456,372)),(56,300));bad.save(out)
   self.assertFalse(p.signal_anomaly_modal(out,small,big))
   bad=im.copy();bad.paste(bad.crop((56,260,456,292)),(56,340));bad.save(out)
   self.assertFalse(p.signal_anomaly_modal(out,small,big))
   bad=im.copy();bad.paste(Image.open(root/'0010-modal.png').crop((10,96,502,160)),(10,96));bad.save(out)
   self.assertFalse(p.signal_anomaly_modal(out,small,big))
  completion=Path(os.environ['COMPLETION_SCREEN_REFERENCE'])
  self.assertEqual(p.sha(completion.read_bytes()),os.environ['COMPLETION_SCREEN_SHA'])
  self.assertTrue(p.research_completed_modal(completion,small,big))
  self.assertFalse(p.research_completed_modal(completion,small,big,p.EVIDENCE))
  for wrong in ('0001-guard.png','0003-current-research.png','0004-research-offers.png','0010-modal.png','0011-modal.png'):
   self.assertFalse(p.research_completed_modal(root/wrong,small,big))
  with tempfile.TemporaryDirectory() as work:
   out=Path(work)/'negative-completion.png';im=Image.open(completion).convert('RGB')
   bad=im.copy();bad.paste(bad.crop((352,292,512,324)),(128,292));bad.save(out)
   self.assertFalse(p.research_completed_modal(out,small,big))
   bad=im.copy();bad.paste(bad.crop((128,292,288,324)),(352,292));bad.save(out)
   self.assertFalse(p.research_completed_modal(out,small,big))
  available=Path(os.environ['AVAILABLE_SCREEN_REFERENCE'])
  self.assertEqual(p.sha(available.read_bytes()),os.environ['AVAILABLE_SCREEN_SHA'])
  self.assertTrue(p.research_available_modal(available,small,big))
  self.assertFalse(p.field_available_modal(available,small,big))
  self.assertFalse(p.field_available_modal(completion,small,big))
  for wrong in ('0001-guard.png','0003-current-research.png','0004-research-offers.png','0010-modal.png','0011-modal.png'):
   self.assertFalse(p.research_available_modal(root/wrong,small,big))
  self.assertFalse(p.research_available_modal(completion,small,big))
  with tempfile.TemporaryDirectory() as work:
   out=Path(work)/'negative-available.png';im=Image.open(available).convert('RGB')
   bad=im.copy();bad.paste(bad.crop((160,330,480,360)),(160,298));bad.save(out)
   self.assertFalse(p.research_available_modal(out,small,big))
   bad=im.copy();bad.paste(bad.crop((144,130,500,164)),(144,96));bad.save(out)
   self.assertFalse(p.research_available_modal(out,small,big))
   bad=im.copy();bad.paste(bad.crop((144,96,500,130)),(144,130));bad.save(out)
   self.assertFalse(p.research_available_modal(out,small,big))
  mapref=Path(os.environ['MAP_SCREEN_REFERENCE'])
  self.assertEqual(p.sha(mapref.read_bytes()),os.environ['MAP_SCREEN_SHA'])
  self.assertTrue(p.checkpoint_map_oracle(mapref,mapref))
  self.assertTrue(p.checkpoint_map_oracle(root/'0001-guard.png',mapref))
  self.assertFalse(p.checkpoint_map_oracle(root/'0010-modal.png',mapref))
  self.assertFalse(p.checkpoint_map_oracle(anomaly,mapref))
  with tempfile.TemporaryDirectory() as work:
   out=Path(work)/'negative-map.png';im=Image.open(mapref).convert('RGB')
   old=im.getpixel((4,4));im.putpixel((4,4),(0,0,0) if old!=(0,0,0) else (255,255,255));im.save(out)
   self.assertFalse(p.checkpoint_map_oracle(out,mapref))


if __name__=='__main__':unittest.main()

