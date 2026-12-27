"""Bounded stock OXCE recovery observer. Import immutable known driver read-only.
Never writes or edits source saves. Only stock UI, engine F5 and cold reload.
"""
from pathlib import Path
import argparse, datetime as dt, json, os, subprocess as sp, time, yaml
from PIL import Image
from progression import (Driver,read_state,check,sha,SHELL,EVIDENCE,RELAY,PASSIVE,OPENING,REPORTS,BRIEF,
                         BASE_INK,RESEARCH_INK,research_pixel_oracle,base_label_oracle,
                         contact2_modal,signal_anomaly_modal,research_completed_modal)
from stock_font_label import match as font_match, observed, read_font
SEED='a9d3077892fa027f76ef28e748ab2e03bcf051ddbcbaf2e87e125b4910ac58ab'
PRE='b2a8622eb247fc3c21e63a65fe84246a4e81cd7e8e1acd04ac5ce8cafd7204b8'
GAME='164e0f1a22df57b39e4e6163629887dbbdf2fdc109ada91d7e0d4abca6110187'
ENGINE='d39ad766c9c2054caa9a1a65e294d1ac93fb2a6de577a5dbe3e938cb66c60038'
MAP_CHROME='9941a5ed00a9d54bb6dd4643476a38ac3dca773dcb6ccff17961804845c553ba'

def validate_failure(before,s):
    check(s['sha']==SEED and before['sha']==PRE,'unadmitted native withdrawal bytes')
    check(before['battle']==OPENING and s['battle'] is None,'withdrawal not resolved')
    check(before['sample']==s['sample']==0 and s['shells']==4 and s['scientists']==4 and s['soldiers']==4,'wrong recovery inventory/personnel')
    check(s['time']>=before['time'] and s['base']==before['base'] and s['craft']['id']==before['craft']['id'],'wrong withdrawal lineage')
    check(not s['projects'] and not s['discovered'] and not s['sites'],'unexpected prior progression')
    check(len(s['missionStats'])==len(before['missionStats'])+1 and s['missionStats'][:-1]==before['missionStats'],'wrong mission history')
    m=s['missionStats'][-1]
    check(m=={'id':0,'type':OPENING,'success':False,'score':0,'markerId':1},'not the exact genuine withdrawal failure')
    check(not s['generatedEvents'].get(BRIEF,0),'brief already generated')

def route(s,prior):
    check(s['base']==prior['base'] and s['craft']['id']==prior['craft']['id'] and s['battle'] is None,'base/craft changed or tactical')
    check(s['sample']==0 and s['soldiers']==4 and s['shells']==4,'recovery sample/personnel/shells changed')
    check(s['time']>=prior['time'] and s['missionStats']==prior['missionStats'],'time or failure record changed')
    check(set(prior['discovered'])<=set(s['discovered']) and not(set(s['discovered'])&{EVIDENCE,PASSIVE,RELAY,*REPORTS}), 'wrong discovery route')
    check(not s['generatedEvents'].get(BRIEF,0),'premature followup brief')

def exact_popup(frame,small,big):
    # Full body region must be one exact stock-font label, no second offer.
    checks=(('Research now available',(132,38,510,70),big,RESEARCH_INK),
            ('Passive signal survey',(90,90,550,190),big,RESEARCH_INK),
            ('OK',(160,298,480,328),small,BASE_INK),
            ('Allocate research',(160,330,480,360),small,BASE_INK))
    try:
        with Image.open(frame) as im: return all(font_match(im,r,f,l,k) for l,r,f,k in checks)
    except (OSError,ValueError): return False

def map_guard(frame):
    with Image.open(frame) as im:
        check(im.size==(640,400) and sha(im.convert('RGB').crop((514,0,640,140)).tobytes())==MAP_CHROME,'native map sidebar not exact')

def filter_state(frame):
    # Pinned stock NewResearchListState.cpp uses getPressed() to filter only NEW;
    # ToggleTextButton starts false. "*" means hasUnseen, NOT selected/pressed.
    # Actual run 52028379337 0004 white/raised default OFF, 0005 inverted ON.
    with Image.open(frame) as im:
        d=sha(im.convert('RGB').crop((106,292,310,324)).tobytes())
    states={'9d105880f7df2218f0571b7d11bc83f6f32a31ad1252e5ff94a58ed14a0204be':False,
            'c6f81810f1d3e45fdb25fecfd19296a6e396bda1da4f459ead0a2aa53cc493ec':True}
    check(d in states,'unrecognized native filter button state');return states[d]

def no_hidden(raw):
    # Pinned RuleResearch.h RESEARCH_STATUS_HIDDEN=3; no hidden rows currently.
    s=list(yaml.safe_load_all(raw))[-1];status=s.get('researchRuleStatus') or {}
    check(isinstance(status,dict) and all(type(v) is int and v!=3 for v in status.values()),'hidden research rule status prevents absence proof')

def scan_rows(frame,font):
    """All 11 visible source-defined rows. Need empty trailing rows (no overflow)."""
    with Image.open(frame) as im:
        rows=[];sample=[];relay=[];passive=[];shell=[]
        for y in range(54,142,8):
            r=(106,2*y,486,2*(y+8));m=observed(im,r,BASE_INK)
            if not m:continue
            rows.append(y+4)
            if font_match(im,r,font,'Examine relay sample',BASE_INK):sample.append(y+4)
            if font_match(im,r,font,'Signal investigation',BASE_INK):relay.append(y+4)
            if font_match(im,r,font,'Passive signal survey',BASE_INK):passive.append(y+4)
            if font_match(im,r,font,'Reference survey shell',BASE_INK):shell.append(y+4)
        check(rows==list(range(58,58+8*len(rows),8)) and len(rows)<11,'rows not contiguous or possible overflow; absence unproved')
        return {'rows':rows,'sample':sample,'relay':relay,'passive':passive,'shell':shell}

class Recovery(Driver):
    def __init__(self,*a):super().__init__(*a);self.recovery_offer_seen=False;self.shell_seen=False
    def dismiss_known(self):
        frame=self.frame('recovery-modal')
        if contact2_modal(frame,self.font): self.click(128,156);return
        if signal_anomaly_modal(frame,self.font,self.bigfont): self.click(128,178);return
        if research_completed_modal(frame,self.font,self.bigfont): self.shell_seen=True;self.click(104,154);return
        if exact_popup(frame,self.font,self.bigfont): self.recovery_offer_seen=True;self.click(160,156);return
        raise RuntimeError(f'unrecognized modal, refusing input: {frame.name}')
    def open_list(self):
        frame=self.frame('map-before-bases');map_guard(frame);self.click(284,17)
        frame=self.frame('base-before-research');research_pixel_oracle(frame);self.click(251,129)
        frame=self.frame('current-research');self.current_research(frame);self.click(80,184)
        frame=self.frame('research-list');self.offer_list(frame);return frame
    def leave_list(self,frame):
        self.offer_list(frame);self.click(215,154)
        frame=self.frame('current-research-return');self.current_research(frame);self.click(238,184)
        frame=self.frame('base-return');base_label_oracle(frame);self.click(251,194)
    def start_shell(self,prior):
        frame=self.open_list();rows=scan_rows(frame,self.font)
        check(len(rows['shell'])==1 and not rows['sample'] and not rows['passive'] and not rows['relay'],'wrong initial offers')
        self.click(153,rows['shell'][0]);frame=self.frame('shell-allocation')
        self.exact(frame,'Reference survey shell',(61,40,271,57),big=True)
        self.exact(frame,'Start project',(169,145,259,161));self.exact(frame,'Increase',(85,100,195,117),big=True)
        self.exact(frame,'Scientists Allocated>0',(61,80,271,97),big=True)
        for _ in range(4):self.click(201,107)
        frame=self.frame('shell-staffed');self.exact(frame,'Reference survey shell',(61,40,271,57),big=True);self.exact(frame,'Start project',(169,145,259,161));self.exact(frame,'Scientists Allocated>4',(61,80,271,97),big=True);self.click(215,153)
        self.leave_list(self.frame('list-after-start'))
        s,_=self.safe_snap('staffed-shell');route(s,prior)
        check(set(s['projects'])=={SHELL} and s['projects'][SHELL]['assigned']==4 and s['scientists']==0,'native shell staffing unproved');return s
    def complete_shell(self,prior):
        for i in range(1,33):
            map_guard(self.frame('map-before-pulse'));sp.run(['xdotool','key','6','sleep','.14','key','1'],check=True);time.sleep(.35)
            s,raw=self.safe_snap('shell-advance-'+str(i));route(s,prior)
            check(0<=(dt.datetime.fromisoformat(s['time'])-dt.datetime.fromisoformat(prior['time'])).total_seconds()<=3*86400,'advance outside bounded time')
            if SHELL in s['discovered']:
                check(not s['projects'] and s['scientists']==4,'native shell not completed');return s,raw
            prior=s
        raise RuntimeError('bounded shell research wait expired')
    def prove_available(self,prior):
        frame=self.open_list()
        pressed=filter_state(frame)
        if pressed:self.click(104,154)
        frame=self.frame('research-list-all-unfiltered');self.offer_list(frame)
        check(filter_state(frame) is False,'new-only filter remains enabled')
        self.exact(frame,'* New only',(53,146,155,162))
        rows=scan_rows(frame,self.font);print('UNFILTERED_RESEARCH_LIST',json.dumps(rows,sort_keys=True))
        check(len(rows['passive'])==1 and not rows['sample'] and not rows['shell'] and not rows['relay'],'unfiltered no-sample recovery offer invariant failed')
        self.leave_list(frame);s,raw=self.safe_snap('unfiltered-passive-offer-proven');route(s,prior);no_hidden(raw)
        check(SHELL in s['discovered'] and s['scientists']==4 and not s['projects'],'shell persistence failed');return s,raw

def main():
    p=argparse.ArgumentParser()
    for key in ('engine','engine-data','game','seed','pre','out'):p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--checkpoint',type=Path);p.add_argument('--popup-reference',type=Path)
    a=p.parse_args();a.out=a.out.resolve();a.engine=a.engine.resolve();a.game=a.game.resolve();a.engine_data=a.engine_data.resolve()
    check(sha(a.engine.read_bytes())==ENGINE and sha(a.game.read_bytes())==GAME,'runtime or candidate mismatch')
    seed=a.seed.read_bytes();initial=read_state(seed);validate_failure(read_state(a.pre.read_bytes()),initial);a.out.mkdir()
    if a.checkpoint is not None:
        checkpoint=a.checkpoint.read_bytes();s0=read_state(checkpoint);route(s0,initial);no_hidden(checkpoint)
        check(s0['sha']=='b06e343613ad317ac169df39130a5af8bc74f60f734def292b1a3383c78bbbd6','wrong genuine completed checkpoint')
        check(set(s0['discovered'])=={SHELL} and s0['scientists']==4 and not s0['projects'],'checkpoint completion unproved')
        check(a.popup_reference is not None and sha(a.popup_reference.read_bytes())=='3a65cbda69688a2c62571081f06529db8d90ade3cb6ae9440e11ce3436c64897','wrong actual one-offer reference')
        fontdir=a.engine_data/'common/Language'
        check(exact_popup(a.popup_reference,read_font(fontdir),read_font(fontdir,big=True)),'actual one-offer popup not exact')
        d=Recovery(a,'no-sample-completed-checkpoint',checkpoint)
        try:
            recalled,cold_raw=d.start();route(recalled,s0);no_hidden(cold_raw)
            check(recalled['discovered']==s0['discovered'] and recalled['scientists']==4 and not recalled['projects'],'first checkpoint cold reload failed')
            s,raw=d.prove_available(recalled)
        finally:d.close()
    else:
        d=Recovery(a,'no-sample-recovery',seed)
        try:
            s,_=d.start();route(s,initial);check(not s['discovered'] and not s['projects'] and s['scientists']==4,'cold withdrawal changed')
            staffed=d.start_shell(s);completed,_=d.complete_shell(staffed)
            s,raw=d.prove_available(completed)
            check(d.shell_seen and d.recovery_offer_seen,'shell/one-offer modal not visually witnessed')
        finally:d.close()
    cold=Recovery(a,'cold-reopen',raw)
    try:
        reloaded,cold_raw=cold.start();route(reloaded,s);no_hidden(cold_raw);check(reloaded['discovered']==s['discovered'] and reloaded['scientists']==4 and not reloaded['projects'],'cold persistence failed')
        recalled,reloaded_raw=cold.prove_available(reloaded)
    finally:cold.close()
    result={'status':'NATIVE_WITHDRAWAL_SHELL_PASSIVE_OFFER_COLD_RELOAD_PASS','source_failure_sha256':SEED,'completed_save_sha256':sha(raw),'cold_reloaded_save_sha256':sha(reloaded_raw),'sample':0,'mission_stats':recalled['missionStats'],'discovered':recalled['discovered']}
    (a.out/'recovery-result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
