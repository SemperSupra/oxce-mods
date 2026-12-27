"""Mechanical stock detection with exact hourly deferral accounting.
Strict hidden-site monotonicity and first-playable timing are NOT qualified.
"""
import argparse, datetime as dt, json, hashlib
from pathlib import Path
import yaml
from progression import Driver,check,sha,read_state,assert_final,followups_ready,followup_signature
from followup import stable,events,GAME_SHA,ENGINE_SHA
from detection import startup,settle,first_guard,FIRST,SECOND

INPUT_SHA='2c07fba7b6a9c2bcf301c00465089382f797b6f38fb559928d638d02602cef77'
PRE_SHA='db385a6236559cdf8ec7d9b0e803969e1b2a6d00ecb401fdb4966d4b6976e21c'
RECEIPT_SHA='05de668ea245306e1b63dc3717c9a0ff8cadce75a956dc777b1c1c4b146da6c1'
MAP_SHA='0cdbded767de4325c5aa52439a02e6acd62c6a9bcb34a7c3ef16d932a044de23'
SITE_SHA='88a3e1bec15e634b311750f1b98cd14535a65223c042fbc57770fbf06e4e0ae2'
SOURCE_BLOB='5b4ea2d66c1e7dfe411a8c89531f044e12405979'

def source_check(raw):
    check(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==SOURCE_BLOB,'wrong exact pinned stock source blob')
    for literal in (b'msite->setSecondsRemaining(msite->getSecondsRemaining() + 3600)',b'break; // only one popup per hour!',
        b'site->setSecondsRemaining(site->getSecondsRemaining() - 30 * 60)',b'msite->setSecondsRemaining(3600)',
        b'case TIME_1HOUR:',b'case TIME_30MIN:'):
        check(literal in raw,'expected source timing rule missing')

def coords(raw):
    game=list(yaml.safe_load_all(raw))[1]
    return [(x['type'],x['deployment'],x['id'],x['lon'],x['lat'],x['texture'],x['race']) for x in game['missionSites']]

def validate_exact(state,prior):
    stable(state,prior)
    check(followup_signature(state)==followup_signature(prior) and len(state['sites'])==2,'site identity drift')
    # Stock GeoscapeState.cpp 905-910: hour first, then half-hour.
    # 2268-2291: detect first unseen, minimum1h for it, defer every other hidden +1h.
    # 1803-1809: each half-hour decrement 1800.
    a=dt.datetime.fromisoformat(prior['time']);b=dt.datetime.fromisoformat(state['time'])
    boundary=a.replace(minute=(a.minute//30)*30,second=0,microsecond=0)+dt.timedelta(minutes=30)
    expected=[dict(x) for x in prior['sites']]
    while boundary<=b:
        if boundary.minute==0:
            chosen=next((x for x in expected if not x['detected']),None)
            if chosen:
                chosen['detected']=True
                chosen['secondsRemaining']=max(3600,chosen['secondsRemaining'])
                for x in expected:
                    if not x['detected']:x['secondsRemaining']+=3600
        for x in expected:x['secondsRemaining']-=1800
        boundary+=dt.timedelta(minutes=30)
    check(expected==state['sites'],'source-derived exact timer/detection accounting mismatch '+json.dumps({'expected':expected,'observed':state['sites']},sort_keys=True))
    check(all(x['secondsRemaining']>0 for x in expected),'site expired')

def main():
    p=argparse.ArgumentParser()
    for k in ('engine','engine-data','game','seed','prior','receipt','map-reference','site-reference','source','out'):
        p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    for k,v in vars(a).items():setattr(a,k,v.resolve())
    for path,digest in ((a.engine,ENGINE_SHA),(a.game,GAME_SHA),(a.seed,INPUT_SHA),(a.prior,PRE_SHA),
        (a.receipt,RECEIPT_SHA),(a.map_reference,MAP_SHA),(a.site_reference,SITE_SHA)):
        check(sha(path.read_bytes())==digest,'admitted bytes mismatch '+str(path))
    source_check(a.source.read_bytes())
    check(first_guard(a.site_reference) and not first_guard(a.map_reference),'actual first detection guard refused')
    raw=a.seed.read_bytes();initial=read_state(raw);preraw=a.prior.read_bytes();before=read_state(preraw)
    rec=json.loads(a.receipt.read_text())
    check(rec['status']=='PARTIAL_NOT_QUALIFIED' and rec['visual_guards']==[FIRST] and
        rec['field_timed_gate']=='FAIL_OBSERVER_GAP_NOT_WAIVED' and rec['checkpoints'][-1]==before,
        'actual parent receipt mismatch')
    validate_exact(initial,before)
    check(coords(raw)==coords(preraw) and not events(raw),'site coordinates or events drift')
    check([x['detected'] for x in initial['sites']]==[True,False] and
          [x['secondsRemaining'] for x in initial['sites']]==[253800,257400],
          'wrong first-detected second-hidden native state')
    a.out.mkdir();result={'status':'PARTIAL_NOT_QUALIFIED','parent_run':'52051991035','input_sha256':INPUT_SHA,
        'strict_monotone_hidden_policy':'FAIL_NOT_WAIVED',
        'first_playable_timing':'NOT_QUALIFIED',
        'field_timed_gate':'FAIL_OBSERVER_GAP_NOT_WAIVED','source_blob':SOURCE_BLOB,
        'prior_brief_acknowledged':True,'prior_first_detection_confirmed':True,
        'visual_guards':[FIRST],'checkpoints':[]}
    seen=result['visual_guards'];d=None;cold=None
    try:
        d=Driver(a,'native-timing-detection',raw);startup(d)
        current=initial
        for i in range(30):
            settle(d,seen,i>0)
            state,final_raw=d.snap('timing-detection-checkpoint-'+str(i))
            validate_exact(state,current);current=state
            check(coords(final_raw)==coords(raw) and not events(final_raw),'site coordinates/events drift')
            result['checkpoints'].append(state)
            if followups_ready(state):break
        else:raise RuntimeError('bounded detection observation exhausted')
        assert_final(state,initial);check(set(seen)=={FIRST,SECOND},'both detection notifications not visually guarded')
        result['completion_save_sha256']=sha(final_raw)
        d.close();d=None
        cold=Driver(a,'cold-timing-detection',final_raw);startup(cold)
        settle(cold,seen)
        recalled,reloaded=cold.snap('timing-detection-cold-reload-save')
        validate_exact(recalled,state);assert_final(recalled,initial)
        check(coords(reloaded)==coords(raw) and not events(reloaded),'site coordinates/events drift after cold')
        result.update(status='NATIVE_DETECTION_SOURCE_TIMER_COLD_PASS',cold_reload_sha256=sha(reloaded),cold_state=recalled)
    finally:
        if d:d.close()
        if cold:cold.close()
        (a.out/'timing-detection-result.json').write_text(json.dumps(result,indent=2))
        print('TIMING_DETECTION_RESULT',json.dumps(result,sort_keys=True),flush=True)
if __name__=='__main__':main()
