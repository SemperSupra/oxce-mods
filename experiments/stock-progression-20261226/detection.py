"""Detection & cold persistence of exact native two hidden sites; no seed edits."""
import argparse,json,time
from pathlib import Path
from PIL import Image
from progression import (Driver,check,sha,read_state,assert_final,followups_ready,
    followup_signature,BASE_INK,checkpoint_map_oracle,contact2_modal)
from followup import stable,events,GAME_SHA,ENGINE_SHA,brief_guard
from stock_font_label import match

INPUT_SHA='9452a39722eaa449b59b16e4638d0e10793611b65579327afa97de539a60754e'
RECEIPT_SHA='14ca0e222ae5aa89176a4f720d66acb477d97a955e3a1ec4949797d37578b0f9'
MAP_SHA='44cbaa0406ec8c6479d4c79c94d721ab6c92decb5c155033968c0b7c4cfcc5be'
SITE_SHA='e0124fd752b43f52b98a3fd8eba72b1c2747f4ecc72614aded55678668dfcbb7'
BRIEF_SHA='4719eeffc2e2f85f411b650239f8447db8d690a7576db84206a1deb6bc1d969f'
FIRST='FIRST RELAY READY FOR RESURVEY'
SECOND='SECOND SIGNAL DETECTED'
# Independently measured disjoint exact BASE_INK masks, actual prior
# run 52051354501 artifact 17953070433. No OCR and no one-line inference.
FIRST_MASKS=(
    ((10,96,502,128),'6dee353f2d056fdecaa1873b8c5d648be8cbaf0c26da6f6e272e73b4fc860266'),
    ((10,128,502,160),'9f70ea3fd030626de4909d5ba7edba48a6a0cf641d3cdefe5cc0fd52d261e7a9'),
)
BUTTON_MASKS=(
    ((56,260,456,292),'9cecd7e684f3f109363de90c39f2b2a813a5936df1077824079bccc1c69794bd'),
    ((56,300,456,332),'3d9137657175c84fa463af45a022015bc3a8858d8467df9a7864a2afa6ca7725'),
    ((56,340,456,372),'8ea65dca6964c0782721b89ba86551c8734d0be23255e51035133227d061fb78'),
)

def masks(im,checks):
    return all(sha(bytes(int(c in BASE_INK) for c in im.crop(rect).getdata()))==digest for rect,digest in checks)

def first_guard(frame):
    with Image.open(frame) as source:
        return source.size==(640,400) and masks(source.convert('RGB'),FIRST_MASKS+BUTTON_MASKS)

def site_guard(frame,d):
    if first_guard(frame):return FIRST
    with Image.open(frame) as source:
        if source.size!=(640,400):return None
        im=source.convert('RGB')
        if not masks(im,BUTTON_MASKS):return None
        # Exact source title, either one line or source word-wrapped split.
        try:
            if match(im,(10,96,502,160),d.bigfont,SECOND,BASE_INK):return SECOND
            if (match(im,(10,96,502,128),d.bigfont,'SECOND SIGNAL',BASE_INK)
                and match(im,(10,128,502,160),d.bigfont,'DETECTED',BASE_INK)):return SECOND
        except ValueError:pass
    return None

def settle(d,seen,advance=False):
    if advance:
        check(checkpoint_map_oracle(d.frame('pre-pulse'),d.args.map_reference),'pulse refused unknown UI')
        d.key('2') # native minute speed only, checked map.
        time.sleep(.2)
    for i in range(12):
        frame=d.frame('settling')
        if checkpoint_map_oracle(frame,d.args.map_reference):
            d.key('1')
            frame=d.frame('map-slow')
            if checkpoint_map_oracle(frame,d.args.map_reference):return
        label=site_guard(frame,d)
        if label:
            check(label not in seen,'unexpected duplicate detected notification')
            seen.append(label); print('NATIVE_EXACT_SITE',label,frame.name,flush=True)
            d.click(128,178);continue
        if contact2_modal(frame,d.font):
            d.click(128,156);continue
        time.sleep(.25) # unknown screen: no key/click
    raise RuntimeError('bounded passive settling exhausted; unknown UI not acted upon')

def validate_state(state,prior):
    stable(state,prior)
    check(followup_signature(state)==followup_signature(prior) and len(state['sites'])==2,'site identity drift')
    before={(x['type'],x['deployment'],x['id']):x for x in prior['sites']}
    for x in state['sites']:
        old=before[(x['type'],x['deployment'],x['id'])]
        check(type(x['secondsRemaining']) is int and 0<x['secondsRemaining']<=old['secondsRemaining'],'expired/increased site duration')
        check(not old['detected'] or x['detected'],'native detection lost')

def startup(d):
    check(d.wait(lambda:'OpenXcom started successfully!' in d.health(),24),'startup missing')
    check(d.wait(lambda:'Loading saved game passed as parameter' in d.health(),14),'load missing')
    time.sleep(2)

def main():
    p=argparse.ArgumentParser()
    for k in ('engine','engine-data','game','seed','receipt','map-reference','site-reference','brief-reference','out'):
        p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    for k,v in vars(a).items():setattr(a,k,v.resolve())
    for path,digest in ((a.engine,ENGINE_SHA),(a.game,GAME_SHA),(a.seed,INPUT_SHA),(a.receipt,RECEIPT_SHA),
        (a.map_reference,MAP_SHA),(a.site_reference,SITE_SHA),(a.brief_reference,BRIEF_SHA)):
        check(sha(path.read_bytes())==digest,'admitted bytes mismatch '+str(path))
    check(first_guard(a.site_reference) and not first_guard(a.map_reference),'first site exact known-modal validation refused')
    check(brief_guard(a.brief_reference,None),'prior actual briefing image refused')
    raw=a.seed.read_bytes();initial=read_state(raw);rec=json.loads(a.receipt.read_text())
    check(rec['status']=='PARTIAL_NOT_QUALIFIED' and rec['visual_guards']==['brief'] and
        rec['field_timed_gate']=='FAIL_OBSERVER_GAP_NOT_WAIVED' and rec['checkpoints'][-1]['state']==initial
        and rec['checkpoints'][-1]['pending_events']==[],'actual parent receipt mismatch')
    check(len(initial['sites'])==2 and all(not x['detected'] and x['secondsRemaining']==257400
        for x in initial['sites']) and not events(raw),'wrong native hidden sites input')
    a.out.mkdir();result={'status':'PARTIAL_NOT_QUALIFIED','parent_run':'52051354501',
        'input_sha256':INPUT_SHA,'prior_brief_acknowledged':True,'field_timed_gate':'FAIL_OBSERVER_GAP_NOT_WAIVED',
        'visual_guards':[],'checkpoints':[]}
    seen=result['visual_guards'];d=None;cold=None
    try:
        d=Driver(a,'native-detection',raw);startup(d)
        current=initial
        for i in range(30):
            settle(d,seen,i>0)
            state,final_raw=d.snap('detection-checkpoint-'+str(i))
            validate_state(state,current);current=state
            check(not events(final_raw),'unexpected pending event')
            result['checkpoints'].append(state)
            if followups_ready(state):break
        else:raise RuntimeError('bounded detection observation exhausted')
        assert_final(state,initial);check(set(seen)=={FIRST,SECOND},'both detection notifications not visually guarded')
        result['completion_save_sha256']=sha(final_raw)
        d.close();d=None
        cold=Driver(a,'cold-detection',final_raw);startup(cold)
        settle(cold,seen)
        recalled,reloaded=cold.snap('detection-cold-reload-save')
        validate_state(recalled,state);assert_final(recalled,initial)
        check(not events(reloaded),'unexpected event after cold')
        result.update(status='NATIVE_TWO_SITE_DETECTION_COLD_RELOAD_PASS',cold_reload_sha256=sha(reloaded),cold_state=recalled)
    finally:
        if d:d.close()
        if cold:cold.close()
        (a.out/'detection-result.json').write_text(json.dumps(result,indent=2))
        print('DETECTION_RESULT',json.dumps(result,sort_keys=True),flush=True)
if __name__=='__main__':main()
