"""Independent stock graph probe: no seed mutations; all decisions via guarded stock UI."""
from pathlib import Path
import argparse,datetime as dt,json,subprocess as sp,time,yaml
from PIL import Image
from progression import Driver,read_state,check,sha,SHELL,BASE_INK,GEO_INK,RESEARCH_INK,CONTACT_TITLE_RECT,research_pixel_oracle,base_label_oracle,contact2_modal,signal_anomaly_modal,assert_route,assert_complete
from stock_font_label import match as font_match,observed
from fixture import A,B,C,D,P,N,LABELS,BASE
ENGINE='d39ad766c9c2054caa9a1a65e294d1ac93fb2a6de577a5dbe3e938cb66c60038';SEED='a9d3077892fa027f76ef28e748ab2e03bcf051ddbcbaf2e87e125b4910ac58ab'
MAP_CHROME='9941a5ed00a9d54bb6dd4643476a38ac3dca773dcb6ccff17961804845c553ba'
NAMES=dict(LABELS,**{SHELL:'Reference survey shell'})
def map_guard(frame):
 with Image.open(frame) as im:return im.size==(640,400) and sha(im.convert('RGB').crop((514,0,640,140)).tobytes())==MAP_CHROME
def filter_state(frame):
 with Image.open(frame) as im:d=sha(im.convert('RGB').crop((106,292,310,324)).tobytes())
 states={'9d105880f7df2218f0571b7d11bc83f6f32a31ad1252e5ff94a58ed14a0204be':False,'c6f81810f1d3e45fdb25fecfd19296a6e396bda1da4f459ead0a2aa53cc493ec':True};check(d in states,'unrecognized native filter button state');return states[d]
def no_hidden(raw):
 s=list(yaml.safe_load_all(raw))[-1];status=s.get('researchRuleStatus') or {};check(isinstance(status,dict) and all(type(v) is int and v!=3 for v in status.values()),'hidden research status prevents absence proof')
def scan(frame,font):
 rows={}
 with Image.open(frame) as im:
  for y in range(54,142,8):
   r=(106,2*y,486,2*(y+8));m=observed(im,r,BASE_INK)
   if not m:continue
   hits=[k for k,l in NAMES.items() if font_match(im,r,font,l,BASE_INK)];check(len(hits)==1,'unrecognized or crossed offer label');check(hits[0] not in rows,'duplicate offer');rows[hits[0]]=y+4
 check(list(rows.values())==list(range(58,58+8*len(rows),8)) and len(rows)<11,'rows not contiguous or possible overflow');return rows
def exact_popup(frame,small,big,title,body,available=False):
 checks=[(title,(132,38,510,70) if available else (158,140,488,172),big,RESEARCH_INK),(body,(90,90,550,190) if available else (100,188,540,236),big,RESEARCH_INK),('OK',(160,298,480,328) if available else (128,292,288,324),small,BASE_INK),('Allocate research' if available else 'View reports',(160,330,480,360) if available else (352,292,512,324),small,BASE_INK)]
 try:
  with Image.open(frame) as im:return all(font_match(im,r,f,l,k) for l,r,f,k in checks)
 except (OSError,ValueError):return False
def blank_report_modal(frame,small):
 # R2 actual AND artifact 17952463199 frames 0014..0027. Exact modal body,
 # both stock button labels and topic-A context required before OK.
 # This guard is not evidence that any project is absent; the subsequent
 # native F5 and complete unfiltered research offer list prove that.
 try:
  with Image.open(frame) as source:
   if source.size!=(640,400):return False
   im=source.convert('RGB')
   if sha(im.crop((32,20,608,380)).tobytes())!='5205b52747d7be1b0a6d61700c08c87fc60c55c8429560d1e9de746e6b224268':return False
   return all(font_match(im,r,small,l,BASE_INK) for l,r in [('OK',(160,298,480,328)),('Allocate research',(160,330,480,360))])
 except (OSError,ValueError):return False
def contact3_modal(frame,small):
 # R3 native AND refusal artifact 17951953982, 0035-popup.png. Only
 # exact CONTACT-3 title plus all prior independent stock controls.
 try:
  with Image.open(frame) as source:
   if source.size!=(640,400):return False
   im=source.convert('RGB')
   if sha(bytes(int(c in GEO_INK) for c in im.crop(CONTACT_TITLE_RECT).getdata()))!='d34bb53d8967cb04742e02a79edaf2769c067d7e031188fbd9d9ba13579cbba5':return False
   return all(font_match(im,r,small,l,GEO_INK) for l,r in [('Detected',(56,138,256,156)),('INTERCEPT',(56,236,456,260)),('CENTER ON CONTACT-TIME=5 Secs',(56,268,456,292)),('CANCEL',(56,300,456,324))])
 except (OSError,ValueError):return False
class Probe(Driver):
 def __init__(self,*a):super().__init__(*a);self.topic=None;self.route=[]
 def settle(self,frame):
  if contact2_modal(frame,self.font):print('PASS_NATIVE_CONTACT_2_CANCEL',frame.name);self.click(128,156);return True
  if self.topic==B and contact3_modal(frame,self.font):print('PASS_NATIVE_EXACT_CONTACT_3_CANCEL',frame.name);self.click(128,156);return True
  if signal_anomaly_modal(frame,self.font,self.bigfont):self.click(128,178);return True
  if self.topic and exact_popup(frame,self.font,self.bigfont,'Research completed',LABELS[self.topic]):print('PASS_NATIVE_RESEARCH_COMPLETION_POPUP',self.topic);self.click(104,154);return True
  if self.topic==A and blank_report_modal(frame,self.font):print('PASS_NATIVE_EXACT_A_REPORT_OK',frame.name);self.click(160,156);return True
  if self.topic in (B,D) and exact_popup(frame,self.font,self.bigfont,'Research now available',LABELS[C],True):print('PASS_NATIVE_CROSS_DOMAIN_AVAILABILITY_POPUP');self.click(160,156);return True
  return False
 def dismiss_known(self):
  frame=self.frame('popup');check(self.settle(frame),'unknown modal, preserving frame '+str(frame))
 def offers(self,expect):
  frame=self.frame('map');check(map_guard(frame),'map identity refusal');self.click(284,17)
  frame=self.frame('base');research_pixel_oracle(frame);self.click(251,129)
  frame=self.frame('current');self.current_research(frame);self.click(80,184)
  frame=self.frame('list');self.offer_list(frame)
  if filter_state(frame):self.click(104,154);frame=self.frame('list-unfiltered')
  check(not filter_state(frame),'filter remains active');rows=scan(frame,self.font);print('UNFILTERED_OFFER_SET',sorted(rows));check(set(rows)==expect,'unexpected native offer set');self.route.append(sorted(rows));return frame,rows
 def leave(self,frame):
  self.offer_list(frame);self.click(215,154);frame=self.frame('current-return');self.current_research(frame);self.click(238,184);frame=self.frame('base-return');base_label_oracle(frame);self.click(251,194)
 def start_topic(self,frame,rows,topic,prior):
  self.topic=topic;self.click(153,rows[topic]);f=self.frame('allocation');self.exact(f,LABELS[topic],(61,40,271,57),big=True);self.exact(f,'Start project',(169,145,259,161));self.exact(f,'Increase',(85,100,195,117),big=True);self.exact(f,'Scientists Allocated>0',(61,80,271,97),big=True)
  for _ in range(4):self.click(201,107)
  f=self.frame('staffed');self.exact(f,LABELS[topic],(61,40,271,57),big=True);self.exact(f,'Start project',(169,145,259,161));self.exact(f,'Scientists Allocated>4',(61,80,271,97),big=True);self.click(215,153);self.leave(self.frame('list-return'));s,raw=self.safe_snap('staffed-'+topic);assert_route(s,prior);check(set(s['projects'])=={topic} and s['projects'][topic]['assigned']==4 and s['scientists']==0,'staffing not proven');return s
 def advance_topic(self,topic,prior):
  for i in range(1,65):
   check(map_guard(self.frame('before-pulse')),'map before pulse');sp.run(['xdotool','key','5'],check=True);time.sleep(.12)
   for _ in range(16):
    f=self.frame('pulse')
    if self.settle(f):continue
    if map_guard(f):
     self.key('1');f=self.frame('after-slow')
     if self.settle(f):continue
     if map_guard(f):break
    time.sleep(.2)
   else:raise RuntimeError('unrecognized modal, preserving frame '+str(f))
   s,raw=self.safe_snap(topic+'-advance-'+str(i));assert_route(s,prior);gap=(dt.datetime.fromisoformat(s['time'])-dt.datetime.fromisoformat(prior['time'])).total_seconds();check(0<=gap<=86400,'time gap exceeded');no_hidden(raw)
   if topic in s['discovered']:
    assert_complete(s,topic,prior);check(s['scientists']==4 and not s['projects'] and s['sample']==0,'unexpected completion state');return s,raw
   prior=s
  raise RuntimeError('bounded completion wait exhausted')
def main():
 p=argparse.ArgumentParser()
 for k in ('engine','engine-data','game','seed','out','fixture-receipt'):p.add_argument('--'+k,type=Path,required=True)
 p.add_argument('--route',choices=['and','alt'],required=True);a=p.parse_args();a.out=a.out.resolve();a.engine=a.engine.resolve();a.game=a.game.resolve();a.engine_data=a.engine_data.resolve();rec=json.loads(a.fixture_receipt.read_text());seed=a.seed.read_bytes();s0=read_state(seed);check(rec['baseline']==BASE and rec['fixture']==sha(a.game.read_bytes()) and rec['fixture_only'] is True and sha(a.engine.read_bytes())==ENGINE and sha(seed)==SEED,'unadmitted input lineage');check(not s0['projects'] and not s0['discovered'] and s0['scientists']==4 and s0['sample']==0 and s0['missionStats'][0]['success'] is False,'wrong native seed');no_hidden(seed);a.out.mkdir()
 expect={SHELL,A,B,D,P};steps=[A,B] if a.route=='and' else [D];d=Probe(a,'advance',seed)
 try:
  s,raw=d.start();assert_route(s,s0);check(s['discovered']==[] and s['scientists']==4,'cold seed changed');no_hidden(raw)
  for topic in steps:
   frame,rows=d.offers(expect);staffed=d.start_topic(frame,rows,topic,s);s,raw=d.advance_topic(topic,staffed);expect.remove(topic)
   if topic==B:expect.add(C)
   if topic==D:expect.remove(B);expect.add(C)
  frame,rows=d.offers(expect);d.leave(frame);s,raw=d.safe_snap('final-offer-set');no_hidden(raw);check(set(s['discovered'])==set(steps) and s['scientists']==4 and not s['projects'],'wrong final discovered state')
 finally:d.close()
 cold=Probe(a,'cold',raw)
 try:
  recalled,coldraw=cold.start();assert_route(recalled,s);check(recalled['discovered']==s['discovered'] and recalled['scientists']==4 and not recalled['projects'],'cold persistence refusal');no_hidden(coldraw);frame,rows=cold.offers(expect);cold.leave(frame)
 finally:cold.close()
 receipt={'route':a.route,'status':'NATIVE_GRAPH_OFFER_AND_COLD_PASS','fixture':rec['fixture'],'input':SEED,'completion':sha(raw),'cold':sha(coldraw),'discovered':s['discovered'],'offer_set':sorted(rows),'initial_and_intermediate':d.route,'scope':'research and facility-service availability only, no tactical payoff or production execution'};(a.out/'result.json').write_text(json.dumps(receipt));print(json.dumps(receipt))
if __name__=='__main__':main()
