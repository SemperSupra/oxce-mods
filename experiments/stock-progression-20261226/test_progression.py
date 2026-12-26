"""Parser/guard unit tests only; synthetic dicts never used as native inputs."""
import copy, unittest, yaml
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
if __name__=='__main__':unittest.main()
