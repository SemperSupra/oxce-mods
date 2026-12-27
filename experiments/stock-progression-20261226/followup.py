"""Exact native post-relay followup observation: read-only seed, gated UI."""
import argparse, datetime as dt, json, time
from pathlib import Path
import yaml
from PIL import Image
from progression import (Driver,check,sha,read_state,assert_route,assert_final,followups_ready,
                         followup_signature,count_event,ORDER,BRIEF,BASE_INK,RESEARCH_INK,
                         read_loaded_map,checkpoint_map_oracle,contact2_modal)
from stock_font_label import match

INPUT_SHA='766fc6ae112b170647f5d3a7d6cabd0d963746c4d1ece05dcf4321f84df71aa0'
COMPLETION_SHA='09254ceeca5c58ecd9e810a3954f5fe563aeac7d2459ceb205bfed6ffc7f28f7'
RECEIPT_SHA='654e6e15aa54c45bd35c5e501bb848f97ed3b26d442714977da1e8c2f3ef23c6'
MAP_SHA='7f8712b66d290a50fedbc0d23e3a407d94b03559f68fef614ada586f21daeac7'
GAME_SHA='164e0f1a22df57b39e4e6163629887dbbdf2fdc109ada91d7e0d4abca6110187'
ENGINE_SHA='d39ad766c9c2054caa9a1a65e294d1ac93fb2a6de577a5dbe3e938cb66c60038'

def events(raw):
    return list(yaml.safe_load_all(raw))[1].get('geoscapeEvents') or []

def stable(state,prior):
    assert_route(state,prior)
    check(set(state['discovered'])==set(ORDER) and not state['projects'] and
          count_event(state)==1,'native relay completion or exactly-once generated brief lost')
    check((state['sample'],state['shells'],state['soldiers'],state['scientists'])==(3,5,3,4),
          'unexpected recovery inventory/personnel delta')
    elapsed=(dt.datetime.fromisoformat(state['time'])-dt.datetime.fromisoformat(prior['time'])).total_seconds()
    check(0<=elapsed<=3600,'more than one-hour observed native interval')

# Actual native run 52051082401 artifact 17952273728; all 12 modal
# frames identical. Independently visually inspected title, body and OK.
BRIEF_FRAME_SHA='a60d7199a3039e0723f10907c1574282c37290363ef6c2e8227d456eed49a7df'
BRIEF_REGIONS=(
    ((84, 46, 556, 78), 'd39a12adbb3b4f22c7803e7ac2a9329126cc4cf1c540e41cb699e70fd11d4d9a'), # title
    ((84, 112, 550, 230), 'e877f7b0ec4ca1e9b3e8831a6dd3a75b65f935d5f6f74d75cbd3a1579e90251d'), # body
    ((212, 316, 428, 352), '89ce3cf72f46eefecef7cba7435f3ce5fd27e57bcdb16a3ed318a5867f91ea18'), # OK
)

def brief_guard(frame,d):
    with Image.open(frame) as source:
        if source.size!=(640,400):return False
        im=source.convert('RGB')
        return all(sha(im.crop(rect).tobytes())==digest for rect,digest in BRIEF_REGIONS)

def site_guard(frame,d):
    with Image.open(frame) as source:
        im=source.convert('RGB')
        for label in ('FIRST RELAY READY FOR RESURVEY','SECOND SIGNAL DETECTED'):
            try:
                if all(match(im,rect,font,word,BASE_INK) for word,rect,font in (
                    (label,(10,96,502,160),d.bigfont),
                    ('INTERCEPT',(56,260,456,292),d.font),
                    ('CENTER ON SITE-TIME=5 Secs',(56,300,456,332),d.font),
                    ('CANCEL',(56,340,456,372),d.font))):return label
            except ValueError:continue
    return None

def settle(d,seen,advance=False):
    if advance:
        check(checkpoint_map_oracle(d.frame('pre-pulse'),d.args.map_reference),'pulse refused unknown UI')
        d.key('3') # bounded 5-minute native increment, only from proved map
        time.sleep(.25)
    for i in range(12):
        frame=d.frame('settling')
        if checkpoint_map_oracle(frame,d.args.map_reference):
            d.key('1')
            frame=d.frame('map-slow')
            if checkpoint_map_oracle(frame,d.args.map_reference):return
        if brief_guard(frame,d):
            check('brief' not in seen,'duplicate visual brief')
            seen.append('brief');print('NATIVE_EXACT_BRIEF',frame.name,flush=True)
            d.click(160,167);continue
        label=site_guard(frame,d)
        if label:
            seen.append(label);print('NATIVE_EXACT_SITE',label,frame.name,flush=True)
            d.click(128,178);continue
        if contact2_modal(frame,d.font):
            seen.append('contact2');d.click(128,156);continue
        # Animation settling only: no key or click on an unknown frame.
        time.sleep(.25)
    raise RuntimeError('bounded passive settling exhausted; unknown UI not acted upon')

def main():
    p=argparse.ArgumentParser()
    for k in ('engine','engine-data','game','seed','completion','receipt','map-reference','brief-reference','out'):
        p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    for k,v in vars(a).items():setattr(a,k,v.resolve())
    for path,expected_sha in ((a.engine,ENGINE_SHA),(a.game,GAME_SHA),(a.seed,INPUT_SHA),
                              (a.completion,COMPLETION_SHA),(a.receipt,RECEIPT_SHA),
                              (a.map_reference,MAP_SHA),(a.brief_reference,BRIEF_FRAME_SHA)):
        check(sha(path.read_bytes())==expected_sha,'admitted bytes mismatch '+str(path))
    check(brief_guard(a.brief_reference,None),'actual measured brief oracle refused reference')
    check(not brief_guard(a.map_reference,None),'brief oracle accepted map')
    rec=json.loads(a.receipt.read_text());raw=a.seed.read_bytes();initial=read_state(raw)
    check(rec['status']=='NATIVE_RELAY_RESEARCH_COMPLETE_COLD_RELOAD_PASS' and
          rec['completion_save_sha256']==COMPLETION_SHA and rec['cold_reload_save_sha256']==INPUT_SHA and
          rec['field_timed_gate']=='FAIL_OBSERVER_GAP_NOT_WAIVED' and rec['brief_visually_observed'] is False
          and rec['followups_ready'] is False,'wrong native owning receipt')
    stable(initial,read_state(a.completion.read_bytes()))
    check(not initial['sites'] and events(raw)==[{'name':BRIEF,'spawnCountdown':30}],
          'input no longer exact pending brief')
    a.out.mkdir();result={'status':'PARTIAL_NOT_QUALIFIED','parent_run':'52029351587',
        'input_sha256':INPUT_SHA,'field_timed_gate':'FAIL_OBSERVER_GAP_NOT_WAIVED',
        'visual_guards':[], 'checkpoints':[]}
    seen=result['visual_guards']; d=None; cold=None
    try:
        d=Driver(a,'native-followup',raw);read_loaded_map(d)
        current=initial
        for i in range(12):
            settle(d,seen,advance=(i>0))
            state,final_raw=d.snap('followup-checkpoint-'+str(i))
            stable(state,current);current=state
            result['checkpoints'].append({'state':state,'pending_events':events(final_raw)})
            if followups_ready(state):break
        else:raise RuntimeError('bounded native followup observation exhausted')
        assert_final(state,initial);check('brief' in seen,'two sites without visually observed brief')
        check(not any(e.get('name')==BRIEF for e in events(final_raw)),'brief still pending after display')
        result['completion_save_sha256']=sha(final_raw)
        d.close();d=None
        cold=Driver(a,'cold-followup',final_raw);read_loaded_map(cold)
        settle(cold,seen)
        recalled,reloaded=cold.snap('followup-cold-reload-save')
        stable(recalled,state);assert_final(recalled,initial)
        check(followup_signature(recalled)==followup_signature(state),'cold site identity drift')
        check(not any(e.get('name')==BRIEF for e in events(reloaded)),'brief unexpectedly pending after cold')
        result.update(status='NATIVE_BRIEF_TWO_FOLLOWUPS_COLD_RELOAD_PASS',cold_reload_sha256=sha(reloaded),cold_state=recalled)
    finally:
        if d:d.close()
        if cold:cold.close()
        (a.out/'followup-result.json').write_text(json.dumps(result,indent=2))
        print('FOLLOWUP_RESULT',json.dumps(result,sort_keys=True),flush=True)
if __name__=='__main__':main()
