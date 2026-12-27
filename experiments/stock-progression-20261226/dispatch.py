"""Native continuation from a captured cold stock save; no state or product edits."""
import argparse, json, time, subprocess as sp
from pathlib import Path
import yaml
from PIL import Image
from progression import Driver,check,sha,read_state,assert_final,checkpoint_map_oracle,BASE_INK,GEO_INK
from followup import stable,events,GAME_SHA,ENGINE_SHA
from detection import startup,settle,FIRST,SECOND
from timing_detection import coords,validate_exact
INPUT_SHA='ac4797410d6da1320657137b3d98a41000a84e932672a19d1dda917ccd0e0ee4'
MAP_SHA='0340efdab7feeee535a953f558b44be0e3215e92e397d0ecfafaddd7995cf1f1'
RECEIPT_SHA='eb03ccccb14aca4f082e1baf1011699a9431911ce6d9b559070df132c3016ffa'
TARGET='FIRST RELAY RESURVEY'
TARGET_TYPE='STR_SF_RESURVEY_SITE'
OTHER='STR_SF_SECOND_SIGNAL_SITE'

def phrase(d,f,phrase,rect,psm=6):
    # Prior actual map screenshot demonstrates Tesseract rendered N as M.
    # Limit normalization to that one observed stock-font confusion; caller
    # requires specific source-defined dialog/control geometry and target name.
    def canon(s):return s.upper().replace('M','N')
    expected=canon(phrase)
    for mode in dict.fromkeys((psm,6,7)):
        if any(expected in canon(s) for s in d.ocr(f,rect,mode)):return True
    return False

def label(d,f,words,rect,big=False):
    for word in words:
        for ink in (BASE_INK,GEO_INK):
            if d.exact(f,word,rect,big=big,required=False,ink=ink):return True
    return any(phrase(d,f,word,rect,7) for word in words)

def map_guard(d,f):
    return checkpoint_map_oracle(f,d.args.map_reference)

def first_marker(d,f):
    # Source-admitted parent has coincident base/site at recorded visual marker.
    # Require identical actual marker crop before selecting the pixel.
    # Markers blink in native Geoscape. Compare the surrounding terrain,
    # never requiring the transient marker pixels to be frozen.
    # A-run exact native artifact 17954679472 established the radar
    # overlay changes around marker. These terrain anchors were identical
    # across prior settling, slow and independent current map frames.
    boxes=((280,150,300,180),(300,196,316,214),(300,175,316,196),(300,214,316,228))
    with Image.open(f) as a, Image.open(d.args.map_reference) as b:
        a=a.convert('RGB');b=b.convert('RGB')
        return all(a.crop(box).tobytes()==b.crop(box).tobytes() for box in boxes)

def confirm_target(d,f):
    return phrase(d,f,'TARGET',(12,72,244,104)) and phrase(d,f,TARGET,(12,72,244,104)) and label(d,f,['OK'],(68,104,118,116))

def target_row(d,f):
    # Stock MultipleTargetsState.h MARGIN=10, SPACING=4, BUTTON_HEIGHT=16;
    # selection is made only when a unique recognized row names the exact site.
    hits=set()
    for n in (2,3,4):
        h=16*n+4*(n-1)+20;y=(200-h)//2+10
        for i in range(n):
            rect=(70,y+20*i,186,y+20*i+16)
            if label(d,f,[TARGET,TARGET+' 1',TARGET+'-1'],rect):hits.add((128,y+i*20+8))
    # Rows for 2/4 can overlap exactly - set dedup; reject any true ambiguity.
    return hits.pop() if len(hits)==1 else None

def exact_other(raw,initial_raw):
    old=next(x for x in coords(initial_raw) if x[1]==OTHER)
    matches=[x for x in coords(raw) if x[1]==OTHER]
    check(matches==[old],'unselected native site identity/coordinates changed')
    g=list(yaml.safe_load_all(raw))[1]
    other=next(x for x in g['missionSites'] if x['deployment']==OTHER)
    check(other['detected'] and other['secondsRemaining']>0,'unselected site lost, hidden or expired')

def verify_dispatch(state,raw,initial,initial_raw):
    assert_final(state,initial);validate_exact(state,initial)
    check(coords(raw)==coords(initial_raw),'native sites moved')
    exact_other(raw,initial_raw)
    dest=state['craft']['dest']
    wanted=next(x for x in coords(initial_raw) if x[1]==TARGET_TYPE)
    check(state['craft']['status']=='STR_OUT' and isinstance(dest,dict),'craft not actually launched')
    check((dest['type'],dest['id'],dest['lon'],dest['lat'])==(TARGET_TYPE,wanted[2],wanted[3],wanted[4]),'wrong native destination')
    return dest

def launch(d,result):
    f=d.frame('native-map-before-launch')
    check(map_guard(d,f) and first_marker(d,f),'known native map/marker not confirmed')
    # Intercept control and table geometry pinned to InterceptState.cpp.
    # map_guard already compared the full sidebar including the actual
    # INTERCEPT button byte-for-byte against the admitted screenshot.
    check(map_guard(d,f),'intercept control sidebar unconfirmed')
    d.click(288,5)
    f=d.frame('intercept-craft-list')
    check(phrase(d,f,'LAUNCH RESPONSE',(10,35,310,64)),'launch response dialog not identified')
    check(phrase(d,f,'RESPONDER',(9,74,105,96)) and phrase(d,f,'READY',(86,74,180,96)),'exact ready craft row not identified')
    d.click(48,83)
    f=d.frame('select-destination')
    check(label(d,f,['SELECT DESTINATION'],(0,0,109,27),big=True) or phrase(d,f,'SELECT DESTINATION',(0,0,109,27)),'select-destination mode not confirmed')
    check(first_marker(d,f),'native destination marker changed')
    d.click(162,102)
    f=d.frame('destination-first-selection')
    if not confirm_target(d,f):
        row=target_row(d,f);check(row is not None,'no unique first-relay target row; preserve screenshot')
        d.click(*row);f=d.frame('destination-confirm')
    check(confirm_target(d,f),'target confirmation did not name original first relay and OK')
    result['guarded_target']='FIRST RELAY RESURVEY'
    # Immediately quick-save after the exact confirmed target button; don't click
    # any unknown landing popup. Native save must attest destination, not observer.
    d.click(93,110)
    f=d.frame('native-post-confirm')
    check(map_guard(d,f),'native map not available after confirmation; no unknown button acted on')
    return d.snap('dispatched-target',optional=True)

def main():
    p=argparse.ArgumentParser()
    for k in ('engine','engine-data','game','seed','receipt','map-reference','out'):
        p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    for k,v in vars(a).items():setattr(a,k,v.resolve())
    for path,digest in ((a.engine,ENGINE_SHA),(a.game,GAME_SHA),(a.seed,INPUT_SHA),(a.receipt,RECEIPT_SHA),(a.map_reference,MAP_SHA)):
        check(sha(path.read_bytes())==digest,'admitted bytes mismatch '+str(path))
    raw=a.seed.read_bytes();initial=read_state(raw);rec=json.loads(a.receipt.read_text())
    check(rec['status']=='NATIVE_DETECTION_SOURCE_TIMER_COLD_PASS' and rec['cold_state']==initial and rec['cold_reload_sha256']==INPUT_SHA,'parent native exact receipt mismatch')
    assert_final(initial,initial);check(initial['craft']['status']=='STR_READY' and initial['craft']['dest'] is None,'prior craft is not ready')
    a.out.mkdir();r={'status':'PARTIAL_NOT_QUALIFIED','parent_run':52052406970,'seed_sha256':INPUT_SHA,'selected':None,'mission_transition':'NOT_RUN','checkpoints':[]};d=None;cold=None
    try:
        d=Driver(a,'native-dispatch',raw);startup(d);settle(d,[FIRST,SECOND])
        got=launch(d,r);check(got is not None,'native dispatch save unavailable; unknown popup left untouched')
        state,after=got;r['checkpoints'].append(state);r['selected']=verify_dispatch(state,after,initial,raw);r['dispatch_sha256']=sha(after)
        r['status']='NATIVE_TARGET_DISPATCH_UNSELECTED_PERSISTENCE_PASS'
        d.close();d=None
        cold=Driver(a,'native-cold-dispatch',after);startup(cold)
        f=cold.frame('cold-dispatch-screen')
        if map_guard(cold,f):
            got=cold.snap('cold-dispatched-target',optional=True)
            if got:
                state2,after2=got;r['checkpoints'].append(state2);verify_dispatch(state2,after2,initial,raw)
                r['status']='NATIVE_TARGET_DISPATCH_COLD_UNSELECTED_PERSISTENCE_PASS';r['cold_sha256']=sha(after2)
        # Attempt actual landing only with positively recognized target and Begin Mission prompts.
        for i in range(60):
            f=cold.frame('landing-observation')
            if map_guard(cold,f):
                # Native 1-minute simulation only on known strategic map.
                cold.key('2')
                time.sleep(.2)
                continue
            if phrase(cold,f,'BEGIN MISSION',(25,125,231,149)) and phrase(cold,f,TARGET,(25,40,231,120)) and label(cold,f,['Yes','YES'],(40,150,120,170)):
                cold.click(80,160);r['mission_transition']='LANDING_APPROVED_NATIVE_TARGET'
                f=cold.frame('actual-mission-briefing');break
            time.sleep(.2)
        if r['mission_transition']=='NOT_RUN':r['mission_transition']='NOT_QUALIFIED_NO_GUARDED_LANDING_WITHIN_BOUND'
        # Separate dispatch status and landing; no tactical completion inferred.
    finally:
        if d:d.close()
        if cold:cold.close()
        (a.out/'dispatch-result.json').write_text(json.dumps(r,indent=2))
        print('DISPATCH_RESULT',json.dumps(r,sort_keys=True),flush=True)
if __name__=='__main__':main()
