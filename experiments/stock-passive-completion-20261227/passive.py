"""Stock no-sample recovery continuation, exact genuine cold checkpoint."""
from pathlib import Path
import argparse, datetime as dt, json, subprocess as sp, time
from PIL import Image
from recovery import Recovery, map_guard, filter_state, scan_rows, no_hidden, exact_popup, ENGINE, GAME
from progression import check, sha, read_state, SHELL, PASSIVE, RELAY, EVIDENCE, REPORTS, BRIEF, BASE_INK, RESEARCH_INK, contact2_modal, signal_anomaly_modal
from stock_font_label import match as font_match
SEED='fbd1696270547c200aabc9b6e2bd8c884dce7569058a35bec66b2040acb8c464'
def invariant(s,prior):
    check(s['base']==prior['base'] and s['craft']['id']==prior['craft']['id'] and s['battle'] is None,'identity or battle changed')
    check(s['sample']==0 and s['shells']==4 and s['soldiers']==4 and s['missionStats']==prior['missionStats'],'no-sample recovery lineage changed')
    check(len(s['missionStats'])==1 and s['missionStats'][0]['success'] is False,'genuine failure record missing')
    check(set(prior['discovered'])<=set(s['discovered']) and set(s['discovered'])<={SHELL,PASSIVE},'unexpected discovery')
    check(s['time']>=prior['time'] and not s['generatedEvents'].get(BRIEF,0),'time/brief invariant')
def popup(frame,small,big,title,body,available=False):
    a=[(title,(132,38,510,70) if available else (158,140,488,172),big,RESEARCH_INK),(body,(90,90,550,190) if available else (100,188,540,236),big,RESEARCH_INK),('OK',(160,298,480,328) if available else (128,292,288,324),small,BASE_INK),('Allocate research' if available else 'View reports',(160,330,480,360) if available else (352,292,512,324),small,BASE_INK)]
    with Image.open(frame) as im:return all(font_match(im,r,f,l,k) for l,r,f,k in a)
class Passive(Recovery):
    def settle(self,f):
        if contact2_modal(f,self.font):self.click(128,156);return True
        if signal_anomaly_modal(f,self.font,self.bigfont):self.click(128,178);return True
        if popup(f,self.font,self.bigfont,'Research completed','Passive signal survey'):
            print('PASS_NATIVE_PASSIVE_COMPLETION',f.name);self.click(104,154);return True
        if popup(f,self.font,self.bigfont,'Research now available','Signal investigation',True):
            print('PASS_NATIVE_RELAY_AVAILABILITY',f.name);self.click(160,156);return True
        return False
    def dismiss_known(self):
        f=self.frame('popup');check(self.settle(f),'unknown popup '+str(f))
    def offers(self,completed):
        f=self.open_list()
        if filter_state(f):self.click(104,154);f=self.frame('all-offers')
        check(not filter_state(f),'unfiltered offers required');rows=scan_rows(f,self.font)
        check(len(rows['rows'])==1 and not rows['sample'] and not rows['shell'],'unexpected candidate offer set')
        check((len(rows['passive']),len(rows['relay']))==((0,1) if completed else (1,0)),'wrong route offer')
        print('UNFILTERED_OFFER_SET',json.dumps(rows));return f,rows
    def start_passive(self,prior):
        f,rows=self.offers(False);self.click(153,rows['passive'][0])
        f=self.frame('passive-allocation');self.exact(f,'Passive signal survey',(61,40,271,57),big=True);self.exact(f,'Start project',(169,145,259,161));self.exact(f,'Increase',(85,100,195,117),big=True);self.exact(f,'Scientists Allocated>0',(61,80,271,97),big=True)
        for _ in range(4):self.click(201,107)
        f=self.frame('staffed');self.exact(f,'Passive signal survey',(61,40,271,57),big=True);self.exact(f,'Scientists Allocated>4',(61,80,271,97),big=True);self.exact(f,'Start project',(169,145,259,161));self.click(215,153);self.leave_list(self.frame('list-return'));s,raw=self.safe_snap('staffed-passive');invariant(s,prior);check(set(s['projects'])=={PASSIVE} and s['projects'][PASSIVE]['assigned']==4 and s['projects'][PASSIVE]['cost']>0 and s['scientists']==0,'staffing not proven');return s
    def advance(self,prior):
        for i in range(1,81):
            map_guard(self.frame('before-pulse'));sp.run(['xdotool','key','5'],check=True);time.sleep(.12)
            for _ in range(16):
                f=self.frame('pulse')
                if self.settle(f):continue
                try:map_guard(f)
                except RuntimeError:time.sleep(.2);continue
                self.key('1');f=self.frame('after-slow')
                if self.settle(f):continue
                try:map_guard(f);break
                except RuntimeError:time.sleep(.2)
            else:raise RuntimeError('unrecognized visual state, preserving '+str(f))
            s,raw=self.safe_snap('passive-advance-'+str(i));invariant(s,prior);no_hidden(raw);check(0<=(dt.datetime.fromisoformat(s['time'])-dt.datetime.fromisoformat(prior['time'])).total_seconds()<=86400,'time gap exceeded')
            if PASSIVE in s['discovered']:
                check(not s['projects'] and s['scientists']==4,'completed study did not release scientists');return s,raw
            prior=s
        raise RuntimeError('bounded passive completion not seen')
def main():
    p=argparse.ArgumentParser()
    for k in ('engine','engine-data','game','seed','out'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    for k in ('engine','engine_data','game','seed','out'):setattr(a,k,getattr(a,k).resolve())
    raw=a.seed.read_bytes();s0=read_state(raw);check(sha(raw)==SEED and sha(a.engine.read_bytes())==ENGINE and sha(a.game.read_bytes())==GAME,'exact native lineage refusal');check(s0['discovered']==[SHELL] and s0['scientists']==4 and not s0['projects'],'unadmitted recovery state');invariant(s0,s0);no_hidden(raw);a.out.mkdir()
    d=Passive(a,'advance',raw)
    try:
        s,r=d.start();invariant(s,s0);check(s['discovered']==[SHELL],'seed changed');staff=d.start_passive(s);s,r=d.advance(staff);f,rows=d.offers(True);d.leave_list(f);s,r=d.safe_snap('relay-offer');invariant(s,s0);no_hidden(r)
    finally:d.close()
    cold=Passive(a,'cold',r)
    try:
        c,cr=cold.start();invariant(c,s);check(c['discovered']==sorted([SHELL,PASSIVE]) and not c['projects'] and c['scientists']==4,'cold completion missing');no_hidden(cr);f,rows=cold.offers(True);cold.leave_list(f)
    finally:cold.close()
    rec={'status':'NATIVE_PASSIVE_COMPLETION_RELAY_OFFER_COLD_PASS','input':SEED,'completion':sha(r),'cold':sha(cr),'discovered':c['discovered'],'offer_set':rows,'sample':c['sample'],'mission_stats':c['missionStats']};(a.out/'result.json').write_text(json.dumps(rec));print(json.dumps(rec))
if __name__=='__main__':main()
